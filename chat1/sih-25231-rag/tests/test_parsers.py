from pathlib import Path
import sys
from types import SimpleNamespace
from typing import Any
import csv

import fitz
from docx import Document
from PIL import Image

from api.app.ingestion import parsers
from api.app.ingestion.parsers import (
    parse_audio,
    parse_csv,
    parse_docx,
    parse_image,
    parse_pdf,
    parse_xlsx,
)


def test_pdf_parser_returns_page_locations(tmp_path: Path) -> None:
    """Extract actual PDF page text and preserve 1-based page locations."""
    file_path = tmp_path / "guide.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Local RAG guide")
    document.save(file_path)
    document.close()

    segments = list(parse_pdf(file_path))

    assert segments == [
        {
            "text": "Local RAG guide",
            "location": {"page": 1},
            "modality": "document",
            "extraction_method": "pymupdf",
        }
    ]


def test_docx_parser_includes_paragraphs_and_table_rows(tmp_path: Path) -> None:
    """Extract Word paragraph and table content with distinct section labels."""
    file_path = tmp_path / "guide.docx"
    document = Document()
    document.add_paragraph("Introduction")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Key"
    table.cell(0, 1).text = "Value"
    document.save(file_path)

    segments = list(parse_docx(file_path))

    assert segments == [
        {
            "text": "Introduction",
            "location": {
                "section": "Paragraph 1",
                "paragraph_number": 1,
            },
            "modality": "document",
            "extraction_method": "python-docx",
        },
        {
            "text": "Key | Value",
            "location": {
                "section": "Table 1, row 1",
                "table_name": "Table 1",
                "row_number": 1,
            },
            "modality": "document",
            "extraction_method": "python-docx",
        },
    ]


def test_image_parser_calls_local_ocr_and_returns_page_metadata(
    tmp_path: Path, monkeypatch: Any
) -> None:
    """Pass the image to pytesseract and return a page-one text segment."""
    image_path = tmp_path / "scan.png"
    Image.new("RGB", (2, 2), color="white").save(image_path)
    monkeypatch.setitem(
        sys.modules,
        "pytesseract",
        SimpleNamespace(image_to_string=lambda image: "  scanned text  "),
    )

    assert list(parse_image(image_path)) == [
        {
            "text": "scanned text",
            "location": {"page": 1},
            "modality": "image",
            "extraction_method": "tesseract_ocr",
            "image_reference": "scan.png",
        }
    ]


def test_audio_parser_uses_cpu_int8_and_formats_start_timestamp(
    tmp_path: Path, monkeypatch: Any
) -> None:
    """Keep Whisper CPU-only and map segment start time to an MM:SS citation."""
    captured: dict[str, Any] = {}

    class FakeWhisperModel:
        """Minimal faster-whisper replacement that records its configuration."""

        def __init__(self, model_name: str, **options: Any) -> None:
            captured["model_name"] = model_name
            captured["options"] = options

        def transcribe(self, audio_path: str, **options: Any) -> tuple[list[Any], None]:
            captured["audio_path"] = audio_path
            captured["transcribe_options"] = options
            return [SimpleNamespace(start=84.8, text=" Spoken words ")], None

    monkeypatch.setitem(
        sys.modules,
        "faster_whisper",
        SimpleNamespace(WhisperModel=FakeWhisperModel),
    )
    audio_path = tmp_path / "meeting.wav"

    segments = list(parse_audio(audio_path))

    assert captured["model_name"] == "tiny.en"
    assert captured["options"]["device"] == "cpu"
    assert captured["options"]["compute_type"] == "int8"
    assert captured["options"]["cpu_threads"] == 2
    assert captured["audio_path"] == str(audio_path)
    assert segments == [
        {
            "text": "Spoken words",
            "location": {"timestamp": "01:24"},
            "modality": "audio",
            "extraction_method": "faster-whisper",
        }
    ]


def test_pdf_parser_ocr_is_limited_to_pages_with_little_text(
    tmp_path: Path, monkeypatch: Any
) -> None:
    """Keep normal PDF text local and OCR only the scanned/low-text page."""
    file_path = tmp_path / "mixed.pdf"
    document = fitz.open()
    text_page = document.new_page()
    text_page.insert_text((72, 72), "This page already contains enough text.")
    document.new_page()
    document.save(file_path)
    document.close()
    calls: list[tuple[int, int]] = []
    monkeypatch.setitem(
        sys.modules,
        "pytesseract",
        SimpleNamespace(
            image_to_string=lambda image: (
                calls.append(image.size) or "Scanned page text"
            )
        ),
    )

    segments = list(parse_pdf(file_path))

    assert len(calls) == 1
    assert [segment["extraction_method"] for segment in segments] == [
        "pymupdf",
        "tesseract_ocr",
    ]
    assert segments[1]["location"] == {"page": 2}


def test_csv_parser_yields_bounded_header_labeled_row_groups(tmp_path: Path) -> None:
    """Keep CSV data searchable by column name without reading one giant block."""
    file_path = tmp_path / "measurements.csv"
    with file_path.open("w", newline="", encoding="utf-8") as source:
        writer = csv.writer(source)
        writer.writerow(["Experiment", "Value"])
        writer.writerow(["A", "3"])
        writer.writerow(["B", "5"])
        writer.writerow(["C", "8"])

    segments = list(parse_csv(file_path, row_group_size=2))

    assert len(segments) == 2
    assert "Experiment: A" in segments[0]["text"]
    assert "Value: 5" in segments[0]["text"]
    assert segments[0]["location"] == {
        "section": "Sheet CSV, rows 2-3",
        "sheet_name": "CSV",
        "row_start": 2,
        "row_end": 3,
    }


def test_xlsx_parser_reads_worksheets_and_preserves_rows(tmp_path: Path) -> None:
    """Read XLSX in read-only mode and label each sheet/row citation."""
    from openpyxl import Workbook

    file_path = tmp_path / "measurements.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Trial A"
    worksheet.append(["Condition", "Result"])
    worksheet.append(["control", 4.2])
    worksheet.append(["treated", 7.1])
    workbook.save(file_path)
    workbook.close()

    segments = list(parse_xlsx(file_path, row_group_size=1))

    assert [segment["location"]["row_start"] for segment in segments] == [2, 3]
    assert segments[0]["location"]["sheet_name"] == "Trial A"
    assert "Condition: control" in segments[0]["text"]
    assert "Result: 4.2" in segments[0]["text"]


def test_image_parser_keeps_ocr_and_cloud_description_separate(
    tmp_path: Path, monkeypatch: Any
) -> None:
    """Keep cloud visual descriptions distinguishable from local OCR text."""
    image_path = tmp_path / "diagram.png"
    Image.new("RGB", (2, 2), color="white").save(image_path)
    monkeypatch.setattr(
        parsers,
        "settings",
        SimpleNamespace(vision_mode="cloud", vision_allow_upload=True),
    )
    monkeypatch.setitem(
        sys.modules,
        "pytesseract",
        SimpleNamespace(image_to_string=lambda image: "Axis labels"),
    )
    monkeypatch.setattr(
        "api.app.ingestion.vision.describe_image",
        lambda path: "A chart with two rising lines.",
    )

    segments = list(parse_image(image_path))

    assert [segment["extraction_method"] for segment in segments] == [
        "tesseract_ocr",
        "cloud_vision",
    ]
    assert [segment["text"] for segment in segments] == [
        "Axis labels",
        "A chart with two rising lines.",
    ]
