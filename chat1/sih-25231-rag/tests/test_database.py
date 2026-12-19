from pathlib import Path
import sqlite3

from api.app import db


def test_document_state_persists_and_can_be_removed(tmp_path: Path):
    """Track processing status in SQLite and return a clean deletion result."""
    database_path = tmp_path / "nested" / "documents.sqlite3"
    db.initialize_database(database_path)

    created = db.create_document(
        "doc-1",
        "manual.pdf",
        "pdf",
        str(tmp_path / "manual.pdf"),
        database_path=database_path,
    )
    assert created["status"] == "processing"
    db.set_document_status("doc-1", "ready", database_path=database_path)
    assert db.list_documents(database_path)[0]["status"] == "ready"
    assert db.delete_document("doc-1", database_path)
    assert db.get_document("doc-1", database_path) is None


def test_status_update_fails_for_unknown_document(tmp_path: Path):
    """Report a missing SQLite record instead of silently ignoring the update."""
    database_path = tmp_path / "documents.sqlite3"
    db.initialize_database(database_path)

    try:
        db.set_document_status("missing", "ready", database_path=database_path)
    except KeyError as error:
        assert "missing" in str(error)
    else:
        raise AssertionError("Expected KeyError for a missing document")


def test_existing_document_table_gets_size_migration(tmp_path: Path):
    """Add the file-size column when upgrading an existing SQLite catalog."""
    database_path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE documents (
                doc_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                file_path TEXT NOT NULL,
                status TEXT NOT NULL,
                error TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )

    db.initialize_database(database_path)

    document = db.create_document(
        "doc-old",
        "old.pdf",
        "pdf",
        str(tmp_path / "old.pdf"),
        database_path=database_path,
    )
    assert document["size_bytes"] == 0


def test_fts_chunk_index_preserves_metadata_and_applies_filters(
    tmp_path: Path,
):
    """Index chunks for keyword retrieval and scope results to selected documents."""
    database_path = tmp_path / "documents.sqlite3"
    db.initialize_database(database_path)
    for doc_id, filename, file_type in (
        ("doc-1", "paper.pdf", "pdf"),
        ("doc-2", "notes.docx", "docx"),
    ):
        db.create_document(
            doc_id,
            filename,
            file_type,
            str(tmp_path / filename),
            database_path=database_path,
        )
        db.set_document_status(doc_id, "ready", database_path=database_path)
    db.insert_chunks(
        [
            {
                "id": "chunk-1",
                "text": "needle and haystack",
                "metadata": {
                    "doc_id": "doc-1",
                    "filename": "paper.pdf",
                    "file_type": "pdf",
                    "page": 7,
                    "location": "page 7",
                },
            },
            {
                "id": "chunk-2",
                "text": "needle in a table",
                "metadata": {
                    "doc_id": "doc-2",
                    "filename": "notes.docx",
                    "file_type": "docx",
                    "section": "Table 1, row 2",
                    "location": "section Table 1, row 2",
                },
            },
        ],
        database_path=database_path,
    )

    results = db.search_lexical(
        "needle", 5, doc_ids=["doc-2"], database_path=database_path
    )

    assert [result["id"] for result in results] == ["chunk-2"]
    assert results[0]["metadata"]["section"] == "Table 1, row 2"


def test_deleting_document_cascades_to_fts_chunks(tmp_path: Path):
    """Remove a document's lexical index as part of the SQLite cascade."""
    database_path = tmp_path / "documents.sqlite3"
    db.initialize_database(database_path)
    db.create_document(
        "doc-1",
        "paper.pdf",
        "pdf",
        str(tmp_path / "paper.pdf"),
        database_path=database_path,
    )
    db.set_document_status("doc-1", "ready", database_path=database_path)
    db.insert_chunks(
        [
            {
                "id": "chunk-1",
                "text": "cascading deletion phrase",
                "metadata": {
                    "doc_id": "doc-1",
                    "filename": "paper.pdf",
                    "file_type": "pdf",
                    "location": "page 1",
                },
            }
        ],
        database_path=database_path,
    )

    assert db.delete_document("doc-1", database_path)

    assert db.search_lexical(
        "cascading", 5, database_path=database_path
    ) == []
