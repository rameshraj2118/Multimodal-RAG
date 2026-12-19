"""Persistent ChromaDB collection for locally embedded document chunks."""

from __future__ import annotations

from typing import Any

from ..config import settings

_client: Any | None = None
_collection: Any | None = None


def get_collection() -> Any:
    """Create or reuse a persistent Chroma collection without loading an embedder."""
    global _client, _collection
    if _collection is None:
        import chromadb

        settings.chroma_dir.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(settings.chroma_dir))
        _collection = _client.get_or_create_collection(
            name="rag_documents",
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )
    return _collection


def delete_document_vectors(doc_id: str) -> None:
    """Remove every indexed chunk that belongs to a document ID."""
    collection = get_collection()
    collection.delete(where={"doc_id": doc_id})
