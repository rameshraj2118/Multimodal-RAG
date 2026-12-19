from typing import Any

from api.app.retrieval import rag_engine


class FakeCollection:
    """A small Chroma-compatible test double for query result shaping."""

    def __init__(self) -> None:
        self.options: dict[str, Any] = {}

    def count(self) -> int:
        """Report a non-empty collection."""
        return 2

    def query(self, **options: Any) -> dict[str, Any]:
        """Capture query filters and return two ranked chunks."""
        self.options = options
        return {
            "documents": [["Chunk one", "Chunk two"]],
            "metadatas": [
                [
                    {
                        "doc_id": "doc-1",
                        "filename": "guide.pdf",
                        "location": "page 1",
                    },
                    {
                        "doc_id": "doc-1",
                        "filename": "guide.pdf",
                        "location": "page 1",
                    },
                ]
            ],
            "distances": [[0.1, 0.2]],
        }


def test_retrieval_applies_document_filter_and_deduplicates_citations(
    monkeypatch: Any,
) -> None:
    """Pass doc_ids into Chroma and return source citations without duplicates."""
    collection = FakeCollection()
    monkeypatch.setattr(rag_engine, "get_collection", lambda: collection)
    monkeypatch.setattr(rag_engine, "embed_text", lambda query: [0.1, 0.2])
    monkeypatch.setattr(rag_engine.db, "ready_document_ids", lambda doc_ids=None: doc_ids or ["doc-1"])
    monkeypatch.setattr(rag_engine.db, "search_lexical", lambda *args, **kwargs: [])

    chunks, citations = rag_engine.retrieve("question", ["doc-1"])

    assert collection.options["where"] == {"doc_id": {"$in": ["doc-1"]}}
    assert len(chunks) == 2
    assert citations == [
        {
            "doc_id": "doc-1",
            "filename": "guide.pdf",
            "location": "page 1",
            "chunk_id": "doc-1:page 1:Chunk one",
        }
    ]
