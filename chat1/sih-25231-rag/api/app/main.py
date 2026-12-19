"""FastAPI routes for local ingestion and hybrid retrieval-augmented chat."""

from __future__ import annotations

import json
import logging
import mimetypes
import uuid
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator, Iterator
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import db
from .config import settings
from .ingestion.pipeline import ingest_file
from .retrieval.rag_engine import (
    generate_answer,
    retrieve,
    stream_answer,
)
from .retrieval.store import delete_document_vectors

logger = logging.getLogger(__name__)
SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".csv",
    ".xlsx",
    ".png",
    ".jpg",
    ".jpeg",
    ".mp3",
    ".wav",
    ".m4a",
}


class QueryPayload(BaseModel):
    """Request body accepted by the backwards-compatible `/query` route."""

    query: str = Field(min_length=1, max_length=4000)
    doc_ids: list[str] | None = Field(default=None, max_length=1000)


class ChatPayload(BaseModel):
    """Request body for streaming grounded chat."""

    query: str = Field(min_length=1, max_length=4000)
    doc_ids: list[str] | None = Field(default=None, max_length=1000)
    filters: list[str] = Field(default_factory=list, max_length=4)
    retrieval_mode: Literal["hybrid", "vector"] = "hybrid"
    top_k: int = Field(default=settings.retrieval_top_k, ge=1, le=40)
    rerank: bool = False


class SearchPayload(BaseModel):
    """Request body used by the dashboard's document search."""

    query: str = Field(min_length=1, max_length=4000)
    filters: list[str] = Field(default_factory=list, max_length=4)
    retrieval_mode: Literal["hybrid", "vector"] = "hybrid"
    top_k: int = Field(default=settings.retrieval_top_k, ge=1, le=40)
    rerank: bool = False


_FILTER_FILE_TYPES = {
    "document": ["pdf", "docx"],
    "spreadsheet": ["csv", "xlsx"],
    "image": ["png", "jpg", "jpeg"],
    "audio": ["mp3", "wav", "m4a"],
}


def _file_types_for_filters(filters: list[str]) -> list[str] | None:
    """Translate UI modality filters to indexed extensions."""
    if not filters:
        return None
    return sorted(
        {
            file_type
            for selected_type in filters
            for file_type in _FILTER_FILE_TYPES.get(selected_type, [])
        }
    )


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    """Prepare persistent local paths and SQLite schema before serving requests."""
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    db.initialize_database()
    _recover_interrupted_operations()
    yield


app = FastAPI(title="SIH-25231 Hybrid RAG API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)


def _safe_filename(upload_filename: str | None) -> str:
    """Reduce client-supplied path strings to a basename safe for local storage."""
    raw_name = (upload_filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    return Path(raw_name).name


def _public_document(document: dict[str, Any]) -> dict[str, Any]:
    """Expose document metadata without disclosing local filesystem paths."""
    public_fields = (
        "doc_id",
        "filename",
        "file_type",
        "size_bytes",
        "status",
        "error",
        "created_at",
    )
    return {field: document[field] for field in public_fields if field in document}


def _sse_event(event_name: str, payload: dict[str, Any]) -> str:
    """Encode one server-sent event as UTF-8-safe JSON."""
    return f"event: {event_name}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _recover_interrupted_operations() -> None:
    """Hide incomplete documents and retry cross-store deletions after a restart."""
    for document in db.list_documents():
        doc_id = str(document["doc_id"])
        status = str(document["status"])
        if status == "processing":
            try:
                delete_document_vectors(doc_id)
                db.delete_document_chunks(doc_id)
                db.set_document_status(
                    doc_id,
                    "failed",
                    "Ingestion was interrupted before it completed.",
                )
            except Exception:
                logger.exception(
                    "Could not clean up interrupted ingestion for document %s",
                    doc_id,
                )
                db.set_document_status(
                    doc_id,
                    "failed",
                    "Ingestion was interrupted; cleanup requires a retry.",
                )
        elif status in {"deleting", "delete_failed"}:
            try:
                delete_document_vectors(doc_id)
                db.delete_document_chunks(doc_id)
                Path(document["file_path"]).unlink(missing_ok=True)
                db.delete_document(doc_id)
            except Exception as error:
                logger.exception(
                    "Could not finish interrupted deletion for document %s",
                    doc_id,
                )
                db.set_document_status(doc_id, "delete_failed", str(error))


@app.get("/health")
@app.get("/api/health")
def health() -> dict[str, str]:
    """Report that the API process is responsive without probing external services."""
    return {"status": "ok"}


@app.get("/api/capabilities")
def capabilities() -> dict[str, Any]:
    """Expose non-secret feature flags so the UI can disclose cloud processing."""
    return {
        "supported_extensions": sorted(SUPPORTED_EXTENSIONS),
        "retrieval_mode": "hybrid",
        "default_top_k": settings.retrieval_top_k,
        "max_top_k": 40,
        "reranking_enabled": settings.rerank_mode != "off",
        "llm_mode": settings.llm_mode,
        "cloud_api_key_configured": bool(settings.cloud_api_key),
        "cloud_vision_enabled": (
            settings.vision_mode == "cloud" and settings.vision_allow_upload
        ),
    }


def _no_context_chat_response() -> StreamingResponse:
    """Return a grounded no-match message without calling an LLM."""
    events = [
        _sse_event(
            "token",
            {"token": "I cannot find this information in your uploaded documents"},
        ),
        _sse_event("sources", {"citations": []}),
        "event: done\ndata: [DONE]\n\n",
    ]
    return StreamingResponse(
        iter(events),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/query")
def query(payload: QueryPayload) -> dict[str, Any]:
    """Keep the original non-streaming route available for existing clients."""
    answer, citations = generate_answer(payload.query, payload.doc_ids)
    return {"answer": answer, "citations": citations}


@app.post("/api/upload")
def upload_document(file: UploadFile = File(...)) -> dict[str, Any]:
    """Save, parse, embed, index, and register one supported document."""
    filename = _safe_filename(file.filename)
    extension = Path(filename).suffix.lower()
    if not filename or extension not in SUPPORTED_EXTENSIONS:
        file.file.close()
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type. Supported extensions: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    doc_id = str(uuid.uuid4())
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    destination = (settings.upload_dir / f"{doc_id}{extension}").resolve()
    total_bytes = 0

    try:
        with destination.open("wb") as saved_file:
            while True:
                block = file.file.read(1024 * 1024)
                if not block:
                    break
                total_bytes += len(block)
                if total_bytes > settings.max_upload_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            f"File exceeds the {settings.max_upload_bytes // (1024 * 1024)} MB upload limit."
                        ),
                    )
                saved_file.write(block)

        if total_bytes == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        document = db.create_document(
            doc_id=doc_id,
            filename=filename,
            file_type=extension.lstrip("."),
            file_path=str(destination),
            size_bytes=total_bytes,
        )
    except HTTPException:
        destination.unlink(missing_ok=True)
        raise
    except OSError as error:
        destination.unlink(missing_ok=True)
        logger.exception("Could not save uploaded file %s", filename)
        raise HTTPException(status_code=500, detail="Could not save the uploaded file.") from error
    finally:
        file.file.close()

    try:
        chunk_count = ingest_file(
            destination,
            doc_id=doc_id,
            filename=filename,
            file_type=extension.lstrip("."),
        )
        db.set_document_status(doc_id, "ready")
    except Exception as error:
        logger.exception("Ingestion failed for document %s", doc_id)
        try:
            delete_document_vectors(doc_id)
            db.delete_document_chunks(doc_id)
        except Exception:
            logger.exception(
                "Could not remove partial indexes for document %s", doc_id
            )
        db.set_document_status(doc_id, "failed", str(error))
        raise HTTPException(
            status_code=502,
            detail=f"Document was saved but ingestion failed: {error}",
        ) from error

    public_document = _public_document(document)
    public_document["status"] = "ready"
    public_document["chunk_count"] = chunk_count
    return {"document": public_document}


@app.get("/api/documents")
def documents() -> dict[str, list[dict[str, Any]]]:
    """Return stored document metadata and each ingestion status."""
    return {"documents": [_public_document(item) for item in db.list_documents()]}


@app.get("/api/documents/{doc_id}/file")
def download_document(doc_id: str) -> FileResponse:
    """Return the uploaded document bytes for a local browser preview/download."""
    document = db.get_document(doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    file_path = Path(document["file_path"])
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Stored document file is missing.")
    media_type = mimetypes.guess_type(document["filename"])[0] or "application/octet-stream"
    return FileResponse(
        file_path,
        media_type=media_type,
        filename=document["filename"],
        content_disposition_type="inline",
    )


@app.post("/api/search")
def search(payload: SearchPayload) -> dict[str, Any]:
    """Return locally retrieved chunks for the dashboard's result list."""
    file_types = _file_types_for_filters(payload.filters)
    if file_types == []:
        return {
            "results": [],
            "query": payload.query,
            "retrieval_mode": payload.retrieval_mode,
            "reranked": False,
        }

    try:
        chunks, _ = retrieve(
            payload.query,
            file_types=file_types,
            limit=payload.top_k,
            mode=payload.retrieval_mode,
            rerank=payload.rerank,
        )
    except Exception as error:
        logger.exception("Document search failed")
        raise HTTPException(status_code=502, detail=str(error)) from error

    maximum_rrf_score = (
        settings.vector_weight
        + (
            settings.lexical_weight
            if payload.retrieval_mode == "hybrid"
            else 0
        )
    ) / (settings.rrf_k + 1)
    results: list[dict[str, Any]] = []
    query_words = {
        word.casefold().strip(".,!?;:")
        for word in payload.query.split()
        if len(word) > 2
    }
    for chunk in chunks:
        metadata = chunk["metadata"]
        rrf_score = float(chunk.get("rrf_score", 0.0))
        score = max(
            0.0,
            min(1.0, rrf_score / maximum_rrf_score if maximum_rrf_score else 0.0),
        )
        results.append(
            {
                "id": chunk.get("id") or metadata.get("doc_id", ""),
                "chunk_id": chunk.get("id") or metadata.get("chunk_id", ""),
                "doc_id": metadata.get("doc_id", ""),
                "type": (
                    "image"
                    if metadata.get("file_type") in {"png", "jpg", "jpeg"}
                    else "spreadsheet"
                    if metadata.get("file_type") in {"csv", "xlsx"}
                    else "audio"
                    if metadata.get("file_type") in {"mp3", "wav", "m4a"}
                    else "document"
                ),
                "title": metadata.get(
                    "original_filename",
                    metadata.get("filename", "Uploaded document"),
                ),
                "content": chunk["text"],
                "source": metadata.get(
                    "original_filename",
                    metadata.get("filename", "Uploaded document"),
                ),
                "relevanceScore": score,
                "retrieval_sources": chunk.get("retrieval_sources", []),
                "modality": metadata.get("modality", "document"),
                "extraction_method": metadata.get("extraction_method", "unknown"),
                "location": metadata.get("location", "unknown location"),
                "timestamp": metadata.get("timestamp"),
                "pageNumber": metadata.get(
                    "page_number", metadata.get("page")
                ),
                "sectionName": metadata.get(
                    "section_name", metadata.get("section")
                ),
                "sheetName": metadata.get("sheet_name"),
                "rowNumber": metadata.get("row_number"),
                "rowStart": metadata.get("row_start"),
                "rowEnd": metadata.get("row_end"),
                "imageReference": metadata.get("image_reference"),
                "keywords": [
                    word for word in sorted(query_words) if word in chunk["text"].casefold()
                ],
            }
        )
    return {
        "results": results,
        "query": payload.query,
        "retrieval_mode": payload.retrieval_mode,
        "reranked": payload.rerank and settings.rerank_mode != "off",
    }


@app.delete("/api/documents/{doc_id}")
def remove_document(doc_id: str) -> dict[str, str]:
    """Remove a document's vectors, SQLite record, and local uploaded file."""
    document = db.get_document(doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    try:
        db.set_document_status(doc_id, "deleting")
        delete_document_vectors(doc_id)
        Path(document["file_path"]).unlink(missing_ok=True)
        if not db.delete_document(doc_id):
            raise RuntimeError("The document record disappeared during deletion.")
    except Exception as error:
        logger.exception("Could not delete document %s", doc_id)
        if db.get_document(doc_id) is not None:
            db.set_document_status(doc_id, "delete_failed", str(error))
        raise HTTPException(
            status_code=500, detail=f"Could not fully delete document: {error}"
        ) from error
    return {"status": "deleted", "doc_id": doc_id}


@app.post("/api/chat")
def chat(payload: ChatPayload) -> StreamingResponse:
    """Stream answer tokens, then emit the retrieved source citations as JSON."""
    file_types = _file_types_for_filters(payload.filters)
    if file_types == []:
        return _no_context_chat_response()
    try:
        chunks, citations = retrieve(
            payload.query,
            payload.doc_ids,
            limit=payload.top_k,
            file_types=file_types,
            mode=payload.retrieval_mode,
            rerank=payload.rerank,
        )
    except Exception as error:
        logger.exception("Could not prepare chat response")
        raise HTTPException(status_code=502, detail=str(error)) from error
    if not chunks:
        return _no_context_chat_response()
    if chunks and settings.llm_mode == "cloud" and not settings.cloud_api_key:
        raise HTTPException(
            status_code=503,
            detail="CLOUD_API_KEY is required when LLM_MODE=cloud.",
        )

    def generate_events() -> Iterator[str]:
        """Yield answer deltas and a final citations event using the SSE format."""
        try:
            for token in stream_answer(payload.query, chunks):
                yield _sse_event("token", {"token": token})
            yield _sse_event("sources", {"citations": citations})
            yield "event: done\ndata: [DONE]\n\n"
        except Exception as error:
            logger.exception("Streaming chat generation failed")
            yield _sse_event("error", {"error": str(error)})

    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
