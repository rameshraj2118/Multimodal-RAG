"""Rebuild local vector and lexical indexes for existing uploaded documents."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from . import db
from .ingestion.pipeline import ingest_file
from .retrieval.store import delete_document_vectors

logger = logging.getLogger(__name__)


def reindex_documents(doc_ids: list[str] | None = None) -> list[dict[str, str | int]]:
    """Recreate chunk metadata, FTS rows, and Chroma vectors from stored originals."""
    db.initialize_database()
    documents = db.list_documents()
    selected = [
        document
        for document in documents
        if (doc_ids is None or document["doc_id"] in doc_ids)
        and document["status"] in {"ready", "failed"}
    ]
    results: list[dict[str, str | int]] = []
    for document in selected:
        doc_id = str(document["doc_id"])
        file_path = Path(str(document["file_path"]))
        try:
            if not file_path.is_file():
                raise FileNotFoundError(
                    f"Stored source file is missing: {file_path.name}"
                )
            db.set_document_status(doc_id, "processing")
            delete_document_vectors(doc_id)
            db.delete_document_chunks(doc_id)
            count = ingest_file(
                file_path,
                doc_id=doc_id,
                filename=str(document["filename"]),
                file_type=str(document["file_type"]),
            )
            db.set_document_status(doc_id, "ready")
            results.append({"doc_id": doc_id, "status": "ready", "chunks": count})
        except Exception as error:
            logger.exception("Could not reindex document %s", doc_id)
            try:
                delete_document_vectors(doc_id)
                db.delete_document_chunks(doc_id)
            except Exception:
                logger.exception("Could not clean partial reindex for %s", doc_id)
            db.set_document_status(doc_id, "failed", str(error))
            results.append({"doc_id": doc_id, "status": "failed", "error": str(error)})
    if doc_ids is not None:
        found_ids = {str(result["doc_id"]) for result in results}
        missing_ids = set(doc_ids) - found_ids
        if missing_ids:
            raise KeyError(
                "Documents not found or not eligible for reindex: "
                + ", ".join(sorted(missing_ids))
            )
    return results


def main() -> None:
    """Run a bounded one-time reindex from the API package directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--doc-id",
        action="append",
        dest="doc_ids",
        help="Reindex only this document ID; may be supplied more than once.",
    )
    arguments = parser.parse_args()
    results = reindex_documents(arguments.doc_ids)
    for result in results:
        print(result)
    if any(result["status"] != "ready" for result in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
