from types import SimpleNamespace
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from api.app import main
from api.app.main import ChatPayload, QueryPayload, SearchPayload


def test_legacy_query_route_returns_answer_and_sources(monkeypatch: Any) -> None:
    """Keep the original route and answer field while adding citations."""
    monkeypatch.setattr(
        main,
        "generate_answer",
        lambda query, doc_ids: ("Grounded answer", [{"filename": "guide.pdf"}]),
    )

    response = main.query(QueryPayload(query="What does the guide say?"))

    assert response == {
        "answer": "Grounded answer",
        "citations": [{"filename": "guide.pdf"}],
    }


def test_chat_stream_ends_with_source_citations(monkeypatch: Any) -> None:
    """Stream retrieved answer text and include citations as a final SSE event."""
    monkeypatch.setattr(
        main,
        "settings",
        SimpleNamespace(llm_mode="cloud", cloud_api_key="test-key"),
    )
    citations = [{"doc_id": "doc-1", "filename": "guide.pdf", "location": "page 2"}]
    monkeypatch.setattr(
        main,
        "retrieve",
        lambda query, doc_ids, **options: (
            [{"text": "source text", "metadata": {}}],
            citations,
        ),
    )
    monkeypatch.setattr(
        main, "stream_answer", lambda query, chunks: iter(["Grounded", " answer"])
    )

    response = TestClient(main.app).post(
        "/api/chat", json={"query": "What does the guide say?"}
    )

    assert response.status_code == 200
    assert 'event: token\ndata: {"token": "Grounded"}' in response.text
    assert '"citations": [{"doc_id": "doc-1", "filename": "guide.pdf", "location": "page 2"}]' in response.text
    assert "event: done\ndata: [DONE]" in response.text


def test_chat_without_matching_chunks_returns_grounded_fallback(
    monkeypatch: Any,
) -> None:
    """Avoid an LLM call when retrieval found no source passages."""
    monkeypatch.setattr(
        main,
        "settings",
        SimpleNamespace(llm_mode="cloud", cloud_api_key=""),
    )
    monkeypatch.setattr(main, "retrieve", lambda query, doc_ids, **options: ([], []))
    monkeypatch.setattr(
        main,
        "stream_answer",
        lambda query, chunks: (_ for _ in ()).throw(AssertionError("unexpected LLM call")),
    )

    response = TestClient(main.app).post(
        "/api/chat", json={"query": "What is in this document?"}
    )

    assert response.status_code == 200
    assert "I cannot find this information in your uploaded documents" in response.text
    assert '"citations": []' in response.text
    assert "event: done\ndata: [DONE]" in response.text


def test_upload_list_and_delete_use_local_document_store(
    monkeypatch: Any, tmp_path: Path
) -> None:
    """Persist upload status and remove the saved file and record on deletion."""
    test_settings = SimpleNamespace(
        llm_mode="cloud",
        cloud_api_key="test-key",
        upload_dir=tmp_path / "uploads",
        chroma_dir=tmp_path / "chroma",
        database_path=tmp_path / "data" / "documents.sqlite3",
        max_upload_bytes=1024,
    )
    monkeypatch.setattr(main, "settings", test_settings)
    monkeypatch.setattr(main.db, "settings", test_settings)

    def fake_ingest(
        file_path: Path, doc_id: str, filename: str, file_type: str
    ) -> int:
        """Check the saved upload before simulating successful indexing."""
        assert file_path.read_bytes() == b"pdf fixture"
        assert filename == "guide.pdf"
        assert file_type == "pdf"
        assert doc_id
        return 2

    monkeypatch.setattr(main, "ingest_file", fake_ingest)
    monkeypatch.setattr(main, "delete_document_vectors", lambda doc_id: None)

    with TestClient(main.app) as client:
        upload_response = client.post(
            "/api/upload",
            files={"file": ("guide.pdf", b"pdf fixture", "application/pdf")},
        )
        assert upload_response.status_code == 200
        document = upload_response.json()["document"]
        assert document["status"] == "ready"
        assert document["chunk_count"] == 2
        assert document["size_bytes"] == len(b"pdf fixture")
        assert "file_path" not in document

        list_response = client.get("/api/documents")
        assert list_response.json()["documents"][0]["doc_id"] == document["doc_id"]
        assert "file_path" not in list_response.json()["documents"][0]

        file_response = client.get(
            f"/api/documents/{document['doc_id']}/file"
        )
        assert file_response.status_code == 200
        assert file_response.content == b"pdf fixture"
        assert file_response.headers["content-type"] == "application/pdf"

        delete_response = client.delete(f"/api/documents/{document['doc_id']}")
        assert delete_response.status_code == 200
        assert client.get("/api/documents").json()["documents"] == []


def test_upload_rejects_unsupported_file_types() -> None:
    """Reject formats that do not have a real parser before creating records."""
    response = TestClient(main.app).post(
        "/api/upload",
        files={"file": ("notes.txt", b"plain text", "text/plain")},
    )

    assert response.status_code == 415


def test_search_route_returns_backend_chunk_shape(monkeypatch: Any) -> None:
    """Translate extension filters and preserve source details for the UI."""
    monkeypatch.setattr(
        main,
        "retrieve",
        lambda query, file_types, **options: (
            [
                {
                    "id": "chunk-1",
                    "text": "Retrieved content",
                    "metadata": {
                        "doc_id": "doc-1",
                        "filename": "guide.pdf",
                        "file_type": "pdf",
                        "location": "page 2",
                        "page": 2,
                    },
                    "distance": 0.2,
                    "rrf_score": (
                        main.settings.vector_weight + main.settings.lexical_weight
                    )
                    / (main.settings.rrf_k + 1)
                    * 0.8,
                    "retrieval_sources": ["semantic", "lexical"],
                }
            ],
            [],
        ),
    )

    response = main.search(SearchPayload(query="guide", filters=["document"]))

    assert response["results"][0]["id"] == "chunk-1"
    assert response["results"][0]["doc_id"] == "doc-1"
    assert response["results"][0]["pageNumber"] == 2
    assert response["results"][0]["relevanceScore"] == 0.8
    assert response["results"][0]["retrieval_sources"] == ["semantic", "lexical"]


def test_capabilities_discloses_cloud_vision_without_exposing_credentials() -> None:
    """Expose whether cloud image upload is active without returning secret values."""
    response = main.capabilities()

    assert response["cloud_vision_enabled"] is False
    assert "vision_api_key" not in response
    assert ".csv" in response["supported_extensions"]
    assert ".xlsx" in response["supported_extensions"]


def test_capabilities_reports_chat_configuration_without_exposing_key(
    monkeypatch: Any,
) -> None:
    """Tell the UI when cloud chat lacks a key without returning the key itself."""
    monkeypatch.setattr(
        main,
        "settings",
        SimpleNamespace(
            retrieval_top_k=4,
            rerank_mode="off",
            llm_mode="cloud",
            cloud_api_key="",
            vision_mode="off",
            vision_allow_upload=False,
        ),
    )

    response = main.capabilities()

    assert response["llm_mode"] == "cloud"
    assert response["cloud_api_key_configured"] is False
    assert "cloud_api_key" not in response


def test_delete_failure_is_recoverable_on_retry(
    monkeypatch: Any, tmp_path: Path
) -> None:
    """Keep a failed deletion visible and allow the same request to finish later."""
    test_settings = SimpleNamespace(
        llm_mode="cloud",
        cloud_api_key="test-key",
        upload_dir=tmp_path / "uploads",
        chroma_dir=tmp_path / "chroma",
        database_path=tmp_path / "data" / "documents.sqlite3",
        max_upload_bytes=1024,
        rerank_mode="off",
        vision_mode="off",
        vision_allow_upload=False,
        retrieval_top_k=4,
        vector_weight=1.0,
        lexical_weight=1.0,
        rrf_k=60,
    )
    monkeypatch.setattr(main, "settings", test_settings)
    monkeypatch.setattr(main.db, "settings", test_settings)
    main.db.initialize_database()
    file_path = test_settings.upload_dir / "doc-1.pdf"
    file_path.parent.mkdir(parents=True)
    file_path.write_bytes(b"pdf")
    main.db.create_document(
        "doc-1", "guide.pdf", "pdf", str(file_path), database_path=None
    )
    main.db.set_document_status("doc-1", "ready")

    def fail_delete(doc_id: str) -> None:
        raise RuntimeError("Chroma is temporarily unavailable")

    monkeypatch.setattr(main, "delete_document_vectors", fail_delete)
    failed_response = TestClient(main.app).delete("/api/documents/doc-1")

    assert failed_response.status_code == 500
    assert main.db.get_document("doc-1")["status"] == "delete_failed"

    monkeypatch.setattr(main, "delete_document_vectors", lambda doc_id: None)
    success_response = TestClient(main.app).delete("/api/documents/doc-1")

    assert success_response.status_code == 200
    assert main.db.get_document("doc-1") is None
    assert not file_path.exists()
