import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from api.app import evaluation


def test_dataset_loader_validates_and_reads_source_locations(tmp_path: Path) -> None:
    """Load curated JSONL labels for a document and a precise source location."""
    dataset_path = tmp_path / "questions.jsonl"
    dataset_path.write_text(
        json.dumps(
            {
                "query": "What changed?",
                "relevant_sources": [
                    {"doc_id": "doc-1", "location_contains": "page 4"}
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    assert evaluation.load_dataset(dataset_path) == [
        {
            "query": "What changed?",
            "relevant_sources": [
                {"doc_id": "doc-1", "location_contains": "page 4"}
            ],
        }
    ]


def test_dataset_loader_reports_invalid_source_rows(tmp_path: Path) -> None:
    """Reject incomplete labels instead of silently evaluating bad ground truth."""
    dataset_path = tmp_path / "questions.jsonl"
    dataset_path.write_text(
        '{"query":"What changed?","relevant_sources":[{"doc_id":"doc-1"}]}\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="line 1"):
        evaluation.load_dataset(dataset_path)


def test_evaluation_reports_ranking_latency_and_citation_correctness(
    monkeypatch: Any,
) -> None:
    """Measure source retrieval and confirm generated citations are grounded."""
    case = {
        "query": "What changed?",
        "relevant_sources": [
            {"doc_id": "doc-1", "location": "page 4"}
        ],
    }
    chunks = [
        {
            "id": "chunk-1",
            "text": "The release changed.",
            "metadata": {
                "doc_id": "doc-1",
                "original_filename": "release.pdf",
                "location": "page 4",
            },
        },
        {
            "id": "chunk-2",
            "text": "An unrelated note.",
            "metadata": {"doc_id": "doc-2", "location": "page 1"},
        },
    ]
    monkeypatch.setattr(
        evaluation,
        "retrieve",
        lambda query, **options: (
            chunks,
            [
                {
                    "doc_id": "doc-1",
                    "filename": "release.pdf",
                    "location": "page 4",
                }
            ],
        ),
    )

    report = evaluation.evaluate_mode(
        [case],
        mode="hybrid",
        top_k=2,
        answerer=lambda query, retrieved: (
            "The release changed [release.pdf, page 4]."
        ),
    )

    assert report["metrics"]["recall_at_k"] == 1.0
    assert report["metrics"]["precision_at_k"] == 0.5
    assert report["metrics"]["mrr"] == 1.0
    assert report["metrics"]["average_retrieval_latency_ms"] >= 0
    assert report["metrics"]["average_response_latency_ms"] >= 0
    assert report["metrics"]["source_citation_correctness"] == 1.0


def test_compare_modes_omits_disabled_reranker(monkeypatch: Any) -> None:
    """Compare vector and RRF without pretending an unconfigured reranker ran."""
    calls: list[tuple[str, bool]] = []
    monkeypatch.setattr(
        evaluation,
        "settings",
        SimpleNamespace(rerank_mode="off"),
    )
    monkeypatch.setattr(
        evaluation,
        "retrieve",
        lambda query, **options: (
            calls.append((options["mode"], options["rerank"]))
            or ([], [] )
        ),
    )

    report = evaluation.compare_modes(
        [
            {
                "query": "What changed?",
                "relevant_sources": [{"doc_id": "doc-1", "location": "page 1"}],
            }
        ],
        top_k=2,
    )

    assert calls == [("vector", False), ("hybrid", False)]
    assert [item["mode"] for item in report["results"]] == ["vector", "hybrid"]
