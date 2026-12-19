import sqlite3
from types import SimpleNamespace
from typing import Any

from api.app.retrieval import rag_engine


class FakeCollection:
    """Provide deterministic vector results and capture applied filters."""

    def __init__(self) -> None:
        self.options: dict[str, Any] = {}

    def count(self) -> int:
        return 3

    def query(self, **options: Any) -> dict[str, Any]:
        self.options = options
        return {
            "ids": [["shared", "semantic-only"]],
            "documents": [["shared passage", "semantic passage"]],
            "metadatas": [
                [
                    {
                        "doc_id": "doc-1",
                        "filename": "paper.pdf",
                        "file_type": "pdf",
                        "location": "page 1",
                    },
                    {
                        "doc_id": "doc-2",
                        "filename": "notes.docx",
                        "file_type": "docx",
                        "location": "Paragraph 3",
                    },
                ]
            ],
            "distances": [[0.1, 0.2]],
        }


def _settings(**overrides: Any) -> SimpleNamespace:
    values = {
        "retrieval_top_k": 3,
        "retrieval_candidates": 8,
        "vector_weight": 1.0,
        "lexical_weight": 1.0,
        "rrf_k": 1,
        "rerank_mode": "off",
        "rerank_candidate_limit": 4,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_hybrid_retrieval_fuses_sources_and_applies_both_filters(
    monkeypatch: Any,
) -> None:
    """Merge matching chunks once and retain the independent retrieval signals."""
    collection = FakeCollection()
    lexical_options: dict[str, Any] = {}

    def search_lexical(
        query: str,
        limit: int,
        doc_ids: list[str] | None = None,
        file_types: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        lexical_options.update(
            query=query,
            limit=limit,
            doc_ids=doc_ids,
            file_types=file_types,
        )
        return [
            {
                "id": "shared",
                "text": "shared passage",
                "metadata": {
                    "doc_id": "doc-1",
                    "filename": "paper.pdf",
                    "file_type": "pdf",
                    "location": "page 1",
                },
                "lexical_score": -0.5,
            },
            {
                "id": "lexical-only",
                "text": "keyword-only passage",
                "metadata": {
                    "doc_id": "doc-1",
                    "filename": "paper.pdf",
                    "file_type": "pdf",
                    "location": "page 2",
                },
                "lexical_score": -0.4,
            },
        ]

    monkeypatch.setattr(rag_engine, "settings", _settings(lexical_weight=2.0))
    monkeypatch.setattr(rag_engine, "get_collection", lambda: collection)
    monkeypatch.setattr(rag_engine, "embed_text", lambda query: [0.1, 0.2])
    monkeypatch.setattr(
        rag_engine.db,
        "ready_document_ids",
        lambda doc_ids=None: doc_ids or ["doc-1", "doc-2"],
    )
    monkeypatch.setattr(rag_engine.db, "search_lexical", search_lexical)

    chunks, citations = rag_engine.retrieve(
        "question",
        doc_ids=["doc-1"],
        file_types=["pdf"],
        limit=3,
    )

    assert collection.options["where"] == {
        "$and": [
            {"doc_id": {"$in": ["doc-1"]}},
            {"file_type": {"$in": ["pdf"]}},
        ]
    }
    assert lexical_options == {
        "query": "question",
        "limit": 3,
        "doc_ids": ["doc-1"],
        "file_types": ["pdf"],
    }
    assert [chunk["id"] for chunk in chunks] == [
        "shared",
        "lexical-only",
        "semantic-only",
    ]
    assert chunks[0]["retrieval_sources"] == ["semantic", "lexical"]
    assert citations[0]["chunk_id"] == "shared"


def test_lexical_failure_falls_back_to_vector_candidates(
    monkeypatch: Any,
) -> None:
    """Keep vector retrieval usable when the optional FTS index is unavailable."""
    collection = FakeCollection()
    monkeypatch.setattr(rag_engine, "settings", _settings())
    monkeypatch.setattr(rag_engine, "get_collection", lambda: collection)
    monkeypatch.setattr(rag_engine, "embed_text", lambda query: [0.1, 0.2])
    monkeypatch.setattr(
        rag_engine.db,
        "ready_document_ids",
        lambda doc_ids=None: doc_ids or ["doc-1", "doc-2"],
    )

    def fail_lexical(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        raise sqlite3.OperationalError("FTS5 not available")

    monkeypatch.setattr(rag_engine.db, "search_lexical", fail_lexical)

    chunks, _ = rag_engine.retrieve("question")

    assert [chunk["id"] for chunk in chunks] == ["shared", "semantic-only"]
    assert all(chunk["retrieval_sources"] == ["semantic"] for chunk in chunks)


def test_vector_mode_skips_lexical_retrieval(monkeypatch: Any) -> None:
    """Allow a vector-only comparison without invoking the FTS5 index."""
    collection = FakeCollection()
    monkeypatch.setattr(rag_engine, "settings", _settings())
    monkeypatch.setattr(rag_engine, "get_collection", lambda: collection)
    monkeypatch.setattr(rag_engine, "embed_text", lambda query: [0.1, 0.2])
    monkeypatch.setattr(
        rag_engine.db,
        "ready_document_ids",
        lambda doc_ids=None: doc_ids or ["doc-1", "doc-2"],
    )
    monkeypatch.setattr(
        rag_engine.db,
        "search_lexical",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("Lexical retrieval should not run in vector mode.")
        ),
    )

    chunks, _ = rag_engine.retrieve("question", mode="vector")

    assert len(chunks) == 2
    assert all(chunk["retrieval_sources"] == ["semantic"] for chunk in chunks)


def test_token_overlap_reranking_is_bounded_and_stable() -> None:
    """Prefer a candidate matching more query terms, preserving stable ties."""
    chunks = [
        {"id": "first", "text": "alpha unrelated words", "rrf_score": 0.9},
        {"id": "second", "text": "alpha beta", "rrf_score": 0.5},
        {"id": "third", "text": "beta alpha", "rrf_score": 0.1},
    ]
    monkeypatch_settings = _settings(
        rerank_mode="token_overlap",
        rerank_candidate_limit=2,
    )
    original_settings = rag_engine.settings
    rag_engine.settings = monkeypatch_settings
    try:
        ranked = rag_engine._rerank_by_token_overlap("alpha beta", chunks)
    finally:
        rag_engine.settings = original_settings

    assert [chunk["id"] for chunk in ranked] == ["second", "first", "third"]
