"""Chunk extracted text, obtain Ollama embeddings, and persist to ChromaDB."""

from __future__ import annotations

import json
import threading
import uuid
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ..config import settings
from ..retrieval.store import get_collection
from .parsers import ExtractedSegment, parse_file

_DEFAULT_CHUNK_TOKENS = 450
_DEFAULT_OVERLAP_TOKENS = 50
_DEFAULT_UPSERT_BATCH_SIZE = 8
_OLLAMA_EMBEDDING_LOCK = threading.Lock()
_INGESTION_LOCK = threading.Lock()


def embed_text(text: str, keep_alive: str = "0") -> list[float]:
    """Request one embedding from Ollama's local `/api/embeddings` endpoint."""
    endpoint = f"{settings.ollama_base_url}/api/embeddings"
    payload = json.dumps(
        {"model": settings.embed_model, "prompt": text, "keep_alive": keep_alive}
    ).encode("utf-8")
    request = Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with _OLLAMA_EMBEDDING_LOCK:
            with urlopen(request, timeout=90) as response:
                result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError) as error:
        raise RuntimeError(
            f"Could not obtain an embedding from Ollama at {endpoint}: {error}"
        ) from error

    embedding = result.get("embedding")
    if not isinstance(embedding, list) or not embedding:
        raise RuntimeError("Ollama returned an empty or invalid embedding.")
    return [float(value) for value in embedding]


def _tokenizer() -> Any:
    """Load the small tokenizer used to enforce the configured chunk token sizes."""
    import tiktoken

    return tiktoken.get_encoding("cl100k_base")


def _format_location(location_data: dict[str, str | int]) -> str:
    """Prefer a concise citation label while keeping all coordinates in metadata."""
    for key in ("section", "page", "page_number", "timestamp", "audio_timestamp"):
        if location_data.get(key) is not None:
            label = "page" if key in {"page", "page_number"} else key
            return f"{label} {location_data[key]}"
    sheet_name = location_data.get("sheet_name")
    if sheet_name is not None:
        start = location_data.get("row_start", location_data.get("row_number"))
        end = location_data.get("row_end", start)
        row_label = str(start) if start == end else f"{start}-{end}"
        return f"Sheet {sheet_name}, rows {row_label}"
    return ", ".join(f"{key} {value}" for key, value in location_data.items())


def iter_chunks(
    segments: Iterable[ExtractedSegment],
    doc_id: str,
    filename: str,
    file_type: str,
    storage_ref: str | None = None,
) -> Iterator[dict[str, Any]]:
    """Split source segments into bounded token windows with traceable metadata."""
    tokenizer = _tokenizer()
    chunk_tokens = int(
        getattr(settings, "chunk_tokens", _DEFAULT_CHUNK_TOKENS)
    )
    overlap_tokens = int(
        getattr(settings, "chunk_overlap_tokens", _DEFAULT_OVERLAP_TOKENS)
    )
    if chunk_tokens < 1 or overlap_tokens < 0 or overlap_tokens >= chunk_tokens:
        raise ValueError("Chunk size must be positive and overlap smaller than size.")
    step = chunk_tokens - overlap_tokens
    chunk_index = 0
    source_ref = storage_ref or Path(filename).name
    modality_by_type = {
        "pdf": "document",
        "docx": "document",
        "csv": "spreadsheet",
        "xlsx": "spreadsheet",
        "csv": "spreadsheet",
        "xlsx": "spreadsheet",
        "png": "image",
        "jpg": "image",
        "jpeg": "image",
        "mp3": "audio",
        "wav": "audio",
        "m4a": "audio",
    }
    method_by_type = {
        "pdf": "pymupdf",
        "docx": "python-docx",
        "csv": "python-csv",
        "xlsx": "openpyxl",
        "csv": "python-csv",
        "xlsx": "openpyxl",
        "png": "tesseract-ocr",
        "jpg": "tesseract-ocr",
        "jpeg": "tesseract-ocr",
        "mp3": "faster-whisper",
        "wav": "faster-whisper",
        "m4a": "faster-whisper",
    }
    for segment in segments:
        tokens = tokenizer.encode(segment["text"], disallowed_special=())
        if not tokens:
            continue
        location_data = segment["location"]
        location = _format_location(location_data)
        for start in range(0, len(tokens), step):
            token_window = tokens[start : start + chunk_tokens]
            if not token_window:
                continue
            chunk_id = str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"hybrid-rag:{doc_id}:{chunk_index}",
                )
            )
            chunk_index += 1
            metadata: dict[str, Any] = {
                "doc_id": doc_id,
                "document_id": doc_id,
                "chunk_id": chunk_id,
                "filename": filename,
                "original_filename": filename,
                "file_type": file_type,
                "location": location or "unknown location",
                "storage_ref": source_ref,
                "modality": segment.get("modality", modality_by_type.get(file_type, "document")),
                "extraction_method": segment.get(
                    "extraction_method", method_by_type.get(file_type, "unknown")
                ),
            }
            metadata.update(location_data)
            for target, source in (
                ("page_number", "page"),
                ("section_name", "section"),
                ("paragraph_number", "paragraph_number"),
                ("table_name", "table_name"),
                ("sheet_name", "sheet_name"),
                ("row_number", "row_number"),
                ("row_start", "row_start"),
                ("row_end", "row_end"),
                ("audio_timestamp", "timestamp"),
            ):
                value = location_data.get(source)
                if value is None and target == "page_number":
                    value = location_data.get("page_number")
                if value is None and target == "audio_timestamp":
                    value = location_data.get("audio_timestamp")
                if value is not None:
                    metadata[target] = value
            image_reference = segment.get("image_reference")
            if image_reference or metadata["modality"] == "image":
                metadata["image_reference"] = image_reference or source_ref
            yield {
                "id": chunk_id,
                "text": tokenizer.decode(token_window),
                "metadata": metadata,
            }


def ingest_file(
    file_path: Path,
    doc_id: str,
    filename: str,
    file_type: str,
) -> int:
    """Parse, chunk, embed, and upsert one file; return the number of chunks."""
    with _INGESTION_LOCK:
        return _ingest_file_locked(file_path, doc_id, filename, file_type)


def _ingest_file_locked(
    file_path: Path,
    doc_id: str,
    filename: str,
    file_type: str,
) -> int:
    """Run one serialized ingestion job to bound native model memory usage."""
    segments = parse_file(file_path)
    chunks = iter_chunks(
        segments,
        doc_id,
        filename,
        file_type,
        storage_ref=file_path.name,
    )
    collection = get_collection()
    batch: list[dict[str, Any]] = []
    total_chunks = 0
    batch_size = int(
        getattr(settings, "embedding_batch_size", _DEFAULT_UPSERT_BATCH_SIZE)
    )
    if batch_size < 1:
        raise ValueError("Embedding batch size must be a positive integer.")

    def upsert_batch(items: list[dict[str, Any]]) -> None:
        """Embed and persist a bounded batch to limit transient RAM use."""
        embeddings = [
            embed_text(item["text"], keep_alive="30s") for item in items
        ]
        collection.upsert(
            ids=[item["id"] for item in items],
            documents=[item["text"] for item in items],
            metadatas=[item["metadata"] for item in items],
            embeddings=embeddings,
        )
        from .. import db

        db.insert_chunks(items)

    for chunk in chunks:
        batch.append(chunk)
        if len(batch) >= batch_size:
            upsert_batch(batch)
            total_chunks += len(batch)
            batch.clear()

    if batch:
        upsert_batch(batch)
        total_chunks += len(batch)

    if total_chunks == 0:
        raise ValueError("No readable text was extracted from the uploaded file.")
    return total_chunks
