"""Incremental text extraction for documents, spreadsheets, images, and audio."""

from __future__ import annotations

import csv
import gc
import logging
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, TypedDict

from ..config import settings

logger = logging.getLogger(__name__)


class ExtractedSegmentBase(TypedDict):
    """Text and source location shared by every parser."""

    text: str
    location: dict[str, str | int]


class ExtractedSegment(ExtractedSegmentBase, total=False):
    """Optional extraction evidence used for provenance and citations."""

    modality: str
    extraction_method: str
    image_reference: str


def parse_pdf(file_path: Path) -> Iterator[ExtractedSegment]:
    """Yield PDF text page by page and OCR only pages with little extracted text."""
    import fitz

    with fitz.open(file_path) as document:
        for page_number, page in enumerate(document, start=1):
            text = page.get_text("text").strip()
            extraction_method = "pymupdf"
            if len(text) < settings.pdf_ocr_min_chars:
                try:
                    import pytesseract
                    from PIL import Image

                    scale = settings.pdf_ocr_dpi / 72
                    pixmap = page.get_pixmap(
                        matrix=fitz.Matrix(scale, scale), alpha=False
                    )
                    image = Image.frombytes(
                        "RGB",
                        (pixmap.width, pixmap.height),
                        pixmap.samples,
                    )
                    try:
                        ocr_text = pytesseract.image_to_string(image).strip()
                    finally:
                        image.close()
                        del pixmap
                        gc.collect()
                    if ocr_text:
                        text = ocr_text
                        extraction_method = "tesseract_ocr"
                except (ImportError, OSError, RuntimeError):
                    logger.exception(
                        "OCR failed for PDF page %s in %s; retaining any extracted text",
                        page_number,
                        file_path.name,
                    )
            if text:
                yield {
                    "text": text,
                    "location": {"page": page_number},
                    "modality": "document",
                    "extraction_method": extraction_method,
                }


def parse_docx(file_path: Path) -> Iterator[ExtractedSegment]:
    """Yield Word paragraphs and table rows with paragraph/table coordinates."""
    from docx import Document

    with file_path.open("rb") as source:
        document = Document(source)
        for paragraph_number, paragraph in enumerate(document.paragraphs, start=1):
            text = paragraph.text.strip()
            if text:
                yield {
                    "text": text,
                    "location": {
                        "section": f"Paragraph {paragraph_number}",
                        "paragraph_number": paragraph_number,
                    },
                    "modality": "document",
                    "extraction_method": "python-docx",
                }

        for table_number, table in enumerate(document.tables, start=1):
            for row_number, row in enumerate(table.rows, start=1):
                text = " | ".join(cell.text.strip() for cell in row.cells).strip()
                if text:
                    yield {
                        "text": text,
                        "location": {
                            "section": f"Table {table_number}, row {row_number}",
                            "table_name": f"Table {table_number}",
                            "row_number": row_number,
                        },
                        "modality": "document",
                        "extraction_method": "python-docx",
                    }


def _cell_text(value: object) -> str:
    """Normalize scalar CSV/XLSX cells without loading spreadsheet-specific models."""
    if value is None:
        return ""
    return str(value).strip()


def _row_group_segments(
    rows: Iterable[tuple[int, tuple[object, ...]]],
    headers: tuple[str, ...],
    sheet_name: str,
    group_size: int,
) -> Iterator[ExtractedSegment]:
    """Render bounded groups of rows with headers and exact source row ranges."""
    group: list[tuple[int, tuple[object, ...]]] = []

    def render(items: list[tuple[int, tuple[object, ...]]]) -> ExtractedSegment:
        """Build one searchable text segment while retaining its row range."""
        lines: list[str] = []
        for row_number, values in items:
            cells = [
                f"{headers[index] if index < len(headers) and headers[index] else 'Column ' + str(index + 1)}: {value}"
                for index, cell in enumerate(values)
                if (value := _cell_text(cell))
            ]
            if cells:
                lines.append(f"Row {row_number}: " + " | ".join(cells))
        first_row, last_row = items[0][0], items[-1][0]
        if first_row == last_row:
            row_label = str(first_row)
        else:
            row_label = f"{first_row}-{last_row}"
        return {
            "text": "\n".join(lines),
            "location": {
                "section": f"Sheet {sheet_name}, rows {row_label}",
                "sheet_name": sheet_name,
                "row_start": first_row,
                "row_end": last_row,
            },
            "modality": "spreadsheet",
            "extraction_method": "spreadsheet_rows",
        }

    for row_number, values in rows:
        group.append((row_number, values))
        if len(group) >= group_size:
            segment = render(group)
            if segment["text"]:
                yield segment
            group.clear()
    if group:
        segment = render(group)
        if segment["text"]:
            yield segment


def parse_csv(
    file_path: Path, row_group_size: int | None = None
) -> Iterator[ExtractedSegment]:
    """Read CSV rows incrementally and preserve header names and 1-based row ranges."""
    group_size = row_group_size or settings.spreadsheet_row_group_size
    if group_size < 1:
        raise ValueError("CSV row group size must be a positive integer.")

    with file_path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        headers = tuple(_cell_text(value) for value in next(reader, []))
        if not any(headers):
            return
        rows = (
            (row_number, tuple(values))
            for row_number, values in enumerate(reader, start=2)
        )
        yield from _row_group_segments(rows, headers, "CSV", group_size)


def parse_xlsx(
    file_path: Path, row_group_size: int | None = None
) -> Iterator[ExtractedSegment]:
    """Read XLSX worksheets in read-only mode and yield bounded row groups."""
    from openpyxl import load_workbook

    group_size = row_group_size or settings.spreadsheet_row_group_size
    if group_size < 1:
        raise ValueError("XLSX row group size must be a positive integer.")

    workbook = load_workbook(file_path, read_only=True, data_only=True)
    try:
        for worksheet in workbook.worksheets:
            rows = worksheet.iter_rows(values_only=True)
            headers = tuple(_cell_text(value) for value in next(rows, ()))
            if not any(headers):
                continue
            indexed_rows = (
                (row_number, tuple(values))
                for row_number, values in enumerate(rows, start=2)
            )
            yield from _row_group_segments(
                indexed_rows, headers, worksheet.title, group_size
            )
    finally:
        workbook.close()


def parse_image(file_path: Path) -> Iterator[ExtractedSegment]:
    """Yield local OCR text and, only when explicitly enabled, a cloud caption."""
    from PIL import Image
    import pytesseract

    Image.MAX_IMAGE_PIXELS = 40_000_000
    try:
        with Image.open(file_path) as image:
            text = pytesseract.image_to_string(image).strip()
    except (OSError, RuntimeError):
        logger.exception(
            "Local OCR failed for %s; checking whether cloud vision is explicitly enabled",
            file_path.name,
        )
        text = ""
    gc.collect()
    if text:
        yield {
            "text": text,
            "location": {"page": 1},
            "modality": "image",
            "extraction_method": "tesseract_ocr",
            "image_reference": file_path.name,
        }

    if settings.vision_mode == "cloud" and settings.vision_allow_upload:
        try:
            from .vision import describe_image

            caption = describe_image(file_path)
        except Exception:
            logger.exception(
                "Optional cloud image description failed for %s; retaining local OCR",
                file_path.name,
            )
        else:
            if caption:
                yield {
                    "text": caption,
                    "location": {"page": 1},
                    "modality": "image",
                    "extraction_method": "cloud_vision",
                    "image_reference": file_path.name,
                }


def _format_timestamp(seconds: float) -> str:
    """Format audio offsets as zero-padded MM:SS timestamps."""
    total_seconds = max(0, int(seconds))
    minutes, remaining_seconds = divmod(total_seconds, 60)
    return f"{minutes:02d}:{remaining_seconds:02d}"


def parse_audio(file_path: Path) -> Iterator[ExtractedSegment]:
    """Transcribe audio incrementally on CPU with the int8 tiny English model."""
    from faster_whisper import WhisperModel

    model = WhisperModel(
        "tiny.en",
        device="cpu",
        compute_type="int8",
        cpu_threads=2,
        num_workers=1,
    )
    raw_segments: Iterable[Any] = ()
    try:
        raw_segments, _ = model.transcribe(
            str(file_path), beam_size=1, vad_filter=True
        )
        for segment in raw_segments:
            text = segment.text.strip()
            if text:
                yield {
                    "text": text,
                    "location": {"timestamp": _format_timestamp(segment.start)},
                    "modality": "audio",
                    "extraction_method": "faster-whisper",
                }
    finally:
        del raw_segments
        del model
        gc.collect()


def parse_file(file_path: Path) -> Iterator[ExtractedSegment]:
    """Dispatch an uploaded path to its CPU-local, incremental extractor."""
    extension = file_path.suffix.lower()
    if extension == ".pdf":
        yield from parse_pdf(file_path)
    elif extension == ".docx":
        yield from parse_docx(file_path)
    elif extension == ".csv":
        yield from parse_csv(file_path)
    elif extension == ".xlsx":
        yield from parse_xlsx(file_path)
    elif extension in {".png", ".jpg", ".jpeg"}:
        yield from parse_image(file_path)
    elif extension in {".mp3", ".wav", ".m4a"}:
        yield from parse_audio(file_path)
    else:
        raise ValueError(f"Unsupported file type: '{extension or 'no extension'}'.")
