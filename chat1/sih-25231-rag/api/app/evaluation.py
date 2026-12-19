"""Offline retrieval and citation evaluation for a manually labeled corpus."""

from __future__ import annotations

import argparse
import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Callable, TypedDict

from .config import settings
from .retrieval.rag_engine import retrieve, stream_answer

logger = logging.getLogger(__name__)


class EvaluationCase(TypedDict):
    """One user query and the source locations expected to answer it."""

    query: str
    relevant_sources: list[dict[str, str]]


Answerer = Callable[[str, list[dict[str, Any]]], str]


def load_dataset(path: Path) -> list[EvaluationCase]:
    """Load JSONL cases and validate required fields with line-specific errors."""
    cases: list[EvaluationCase] = []
    with path.open("r", encoding="utf-8") as source:
        for line_number, raw_line in enumerate(source, start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid JSON on evaluation dataset line {line_number}: {error}"
                ) from error
            query = item.get("query") if isinstance(item, dict) else None
            relevant = (
                item.get("relevant_sources") if isinstance(item, dict) else None
            )
            if not isinstance(query, str) or not query.strip():
                raise ValueError(
                    f"Evaluation dataset line {line_number} needs a non-empty query."
                )
            if not isinstance(relevant, list) or not relevant:
                raise ValueError(
                    f"Evaluation dataset line {line_number} needs relevant_sources."
                )
            for source_item in relevant:
                if (
                    not isinstance(source_item, dict)
                    or not isinstance(source_item.get("doc_id"), str)
                    or not (
                        isinstance(source_item.get("location"), str)
                        or isinstance(source_item.get("location_contains"), str)
                    )
                ):
                    raise ValueError(
                        f"Evaluation dataset line {line_number} has an invalid source; "
                        "provide doc_id and location or location_contains."
                    )
            cases.append(
                {"query": query.strip(), "relevant_sources": relevant}
            )
    if not cases:
        raise ValueError("The evaluation dataset contains no labeled queries.")
    return cases


def _source_matches(
    result: dict[str, Any], expected: dict[str, str]
) -> bool:
    """Compare a retrieved chunk with one expected document/source location."""
    metadata = result.get("metadata", {})
    doc_id = str(metadata.get("doc_id", metadata.get("document_id", "")))
    if doc_id != expected["doc_id"]:
        return False
    location = str(metadata.get("location", ""))
    if "location" in expected:
        return location == expected["location"]
    return expected["location_contains"].casefold() in location.casefold()


def _citation_correctness(answer: str, chunks: list[dict[str, Any]]) -> float:
    """Measure the fraction of inline citations that match retrieved chunk sources."""
    allowed = {
        (
            str(
                chunk["metadata"].get(
                    "original_filename", chunk["metadata"].get("filename", "")
                )
            ).casefold(),
            str(chunk["metadata"].get("location", "")).casefold(),
        )
        for chunk in chunks
    }
    citations = re.findall(r"\[([^\[\],]+),\s*([^\[\]]+)\]", answer)
    if not citations:
        return 0.0
    correct = sum(
        (filename.strip().casefold(), location.strip().casefold()) in allowed
        for filename, location in citations
    )
    return correct / len(citations)


def evaluate_mode(
    cases: list[EvaluationCase],
    *,
    mode: str,
    top_k: int,
    rerank: bool = False,
    answerer: Answerer | None = None,
) -> dict[str, Any]:
    """Evaluate one retrieval mode and report ranking/latency/citation metrics."""
    if not cases:
        raise ValueError("At least one evaluation case is required.")
    if top_k < 1:
        raise ValueError("top_k must be a positive integer.")

    query_reports: list[dict[str, Any]] = []
    retrieval_latencies: list[float] = []
    response_latencies: list[float] = []
    citation_scores: list[float] = []
    for case in cases:
        started = time.perf_counter()
        chunks, citations = retrieve(
            case["query"],
            limit=top_k,
            mode=mode,
            rerank=rerank,
        )
        retrieved_at = time.perf_counter()
        retrieval_ms = (retrieved_at - started) * 1000
        retrieval_latencies.append(retrieval_ms)

        answer = ""
        if answerer is not None:
            answer = answerer(case["query"], chunks)
            response_latencies.append((time.perf_counter() - started) * 1000)
            citation_scores.append(_citation_correctness(answer, chunks))

        expected = case["relevant_sources"]
        relevant_ranks = [
            rank
            for rank, chunk in enumerate(chunks, start=1)
            if any(_source_matches(chunk, source) for source in expected)
        ]
        expected_found = sum(
            any(_source_matches(chunk, source) for chunk in chunks)
            for source in expected
        )
        query_reports.append(
            {
                "query": case["query"],
                "retrieved_chunk_ids": [str(chunk["id"]) for chunk in chunks],
                "retrieved_sources": citations,
                "recall_at_k": expected_found / len(expected),
                "precision_at_k": len(relevant_ranks) / top_k,
                "reciprocal_rank": (
                    1 / relevant_ranks[0] if relevant_ranks else 0.0
                ),
                "retrieval_latency_ms": retrieval_ms,
                "response_latency_ms": (
                    response_latencies[-1] if answerer is not None else None
                ),
                "source_citation_correctness": (
                    citation_scores[-1] if answerer is not None else None
                ),
            }
        )

    return {
        "mode": mode,
        "rerank": rerank,
        "top_k": top_k,
        "query_count": len(query_reports),
        "metrics": {
            "recall_at_k": sum(item["recall_at_k"] for item in query_reports)
            / len(query_reports),
            "precision_at_k": sum(
                item["precision_at_k"] for item in query_reports
            )
            / len(query_reports),
            "mrr": sum(item["reciprocal_rank"] for item in query_reports)
            / len(query_reports),
            "average_retrieval_latency_ms": sum(retrieval_latencies)
            / len(retrieval_latencies),
            "average_response_latency_ms": (
                sum(response_latencies) / len(response_latencies)
                if response_latencies
                else None
            ),
            "source_citation_correctness": (
                sum(citation_scores) / len(citation_scores)
                if citation_scores
                else None
            ),
        },
        "queries": query_reports,
    }


def compare_modes(
    cases: list[EvaluationCase],
    *,
    top_k: int,
    answerer: Answerer | None = None,
) -> dict[str, Any]:
    """Compare vector, hybrid RRF, and configured optional reranking fairly."""
    results = [
        evaluate_mode(
            cases,
            mode="vector",
            top_k=top_k,
            answerer=answerer,
        ),
        evaluate_mode(
            cases,
            mode="hybrid",
            top_k=top_k,
            answerer=answerer,
        ),
    ]
    if settings.rerank_mode != "off":
        results.append(
            evaluate_mode(
                cases,
                mode="hybrid",
                top_k=top_k,
                rerank=True,
                answerer=answerer,
            )
        )
    return {
        "dataset_size": len(cases),
        "top_k": top_k,
        "generation_included": answerer is not None,
        "results": results,
    }


def _configured_answerer(
    query: str, chunks: list[dict[str, Any]]
) -> str:
    """Generate an answer only when the caller explicitly requests model timing."""
    return "".join(stream_answer(query, chunks))


def main() -> None:
    """Run the comparison CLI and optionally save a JSON evaluation report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--top-k", type=int, default=settings.retrieval_top_k)
    parser.add_argument(
        "--include-generation",
        action="store_true",
        help="Call the configured LLM; cloud mode sends query and retrieved text to its provider.",
    )
    arguments = parser.parse_args()
    cases = load_dataset(arguments.dataset)
    report = compare_modes(
        cases,
        top_k=arguments.top_k,
        answerer=_configured_answerer if arguments.include_generation else None,
    )
    report["dataset"] = str(arguments.dataset)
    serialized = json.dumps(report, indent=2, ensure_ascii=False)
    if arguments.output:
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        arguments.output.write_text(serialized + "\n", encoding="utf-8")
        print(f"Evaluation report written to {arguments.output}")
    else:
        print(serialized)


if __name__ == "__main__":
    main()
