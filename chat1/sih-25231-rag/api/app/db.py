"""SQLite persistence for uploaded document records."""

from __future__ import annotations

import json
import logging
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from .config import settings

logger = logging.getLogger(__name__)


def _connect(database_path: Path | None = None) -> sqlite3.Connection:
    """Open a row-mapped SQLite connection and ensure its parent directory exists."""
    path = database_path or settings.database_path
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(database_path: Path | None = None) -> None:
    """Create or migrate the document catalog and optional FTS5 chunk index."""
    with closing(_connect(database_path)) as connection:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL DEFAULT 0,
                    file_path TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error TEXT,
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                )
                """
            )
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(documents)").fetchall()
            }
            if "size_bytes" not in columns:
                connection.execute(
                    "ALTER TABLE documents ADD COLUMN size_bytes INTEGER NOT NULL DEFAULT 0"
                )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
                    filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    text TEXT NOT NULL,
                    metadata_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_chunks_doc_type "
                "ON chunks(doc_id, file_type)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_documents_status "
                "ON documents(status)"
            )
            try:
                connection.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts
                    USING fts5(text, content='chunks', content_rowid='rowid')
                    """
                )
                connection.executescript(
                    """
                    CREATE TRIGGER IF NOT EXISTS chunks_fts_insert
                    AFTER INSERT ON chunks BEGIN
                        INSERT INTO chunks_fts(rowid, text)
                        VALUES (new.rowid, new.text);
                    END;
                    CREATE TRIGGER IF NOT EXISTS chunks_fts_delete
                    AFTER DELETE ON chunks BEGIN
                        INSERT INTO chunks_fts(chunks_fts, rowid, text)
                        VALUES ('delete', old.rowid, old.text);
                    END;
                    CREATE TRIGGER IF NOT EXISTS chunks_fts_update
                    AFTER UPDATE OF text ON chunks BEGIN
                        INSERT INTO chunks_fts(chunks_fts, rowid, text)
                        VALUES ('delete', old.rowid, old.text);
                        INSERT INTO chunks_fts(rowid, text)
                        VALUES (new.rowid, new.text);
                    END;
                    """
                )
            except sqlite3.OperationalError as error:
                logger.warning(
                    "SQLite FTS5 is unavailable; lexical retrieval will be disabled: %s",
                    error,
                )


def create_document(
    doc_id: str,
    filename: str,
    file_type: str,
    file_path: str,
    size_bytes: int = 0,
    database_path: Path | None = None,
) -> dict[str, Any]:
    """Persist a document in its initial processing state and return its row."""
    with closing(_connect(database_path)) as connection:
        with connection:
            connection.execute(
                """
                INSERT INTO documents
                    (doc_id, filename, file_type, size_bytes, file_path, status)
                VALUES (?, ?, ?, ?, ?, 'processing')
                """,
                (doc_id, filename, file_type, size_bytes, file_path),
            )
    document = get_document(doc_id, database_path)
    if document is None:
        raise RuntimeError("The uploaded document record could not be read back.")
    return document


def set_document_status(
    doc_id: str,
    status: str,
    error: str | None = None,
    database_path: Path | None = None,
) -> None:
    """Update an ingestion status and its optional failure reason."""
    with closing(_connect(database_path)) as connection:
        with connection:
            cursor = connection.execute(
                "UPDATE documents SET status = ?, error = ? WHERE doc_id = ?",
                (status, error, doc_id),
            )
            if cursor.rowcount != 1:
                raise KeyError(f"Document '{doc_id}' does not exist.")


def get_document(
    doc_id: str, database_path: Path | None = None
) -> dict[str, Any] | None:
    """Return one document row as a dictionary, or None when it is absent."""
    with closing(_connect(database_path)) as connection:
        row = connection.execute(
            "SELECT * FROM documents WHERE doc_id = ?", (doc_id,)
        ).fetchone()
    return dict(row) if row is not None else None


def list_documents(database_path: Path | None = None) -> list[dict[str, Any]]:
    """Return all uploaded document records, newest first."""
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            "SELECT * FROM documents ORDER BY created_at DESC, doc_id"
        ).fetchall()
    return [dict(row) for row in rows]


def ready_document_ids(
    doc_ids: list[str] | None = None,
    database_path: Path | None = None,
) -> list[str]:
    """Return indexed document IDs that completed ingestion successfully."""
    if doc_ids == []:
        return []
    sql = "SELECT doc_id FROM documents WHERE status = 'ready'"
    parameters: list[Any] = []
    if doc_ids is not None:
        sql += f" AND doc_id IN ({','.join('?' for _ in doc_ids)})"
        parameters.extend(doc_ids)
    sql += " ORDER BY doc_id"
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(sql, parameters).fetchall()
    return [str(row["doc_id"]) for row in rows]


def delete_document(doc_id: str, database_path: Path | None = None) -> bool:
    """Delete one document row and report whether a row was removed."""
    with closing(_connect(database_path)) as connection:
        with connection:
            cursor = connection.execute(
                "DELETE FROM documents WHERE doc_id = ?", (doc_id,)
            )
            return cursor.rowcount == 1


def insert_chunks(
    chunks: list[dict[str, Any]], database_path: Path | None = None
) -> None:
    """Persist chunk text and source metadata, updating FTS5 through SQLite triggers."""
    if not chunks:
        return

    with closing(_connect(database_path)) as connection:
        with connection:
            connection.executemany(
                """
                INSERT INTO chunks
                    (chunk_id, doc_id, filename, file_type, text, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(chunk_id) DO UPDATE SET
                    doc_id = excluded.doc_id,
                    filename = excluded.filename,
                    file_type = excluded.file_type,
                    text = excluded.text,
                    metadata_json = excluded.metadata_json
                """,
                [
                    (
                        str(chunk["id"]),
                        str(chunk["metadata"]["doc_id"]),
                        str(chunk["metadata"]["filename"]),
                        str(chunk["metadata"]["file_type"]),
                        str(chunk["text"]),
                        json.dumps(
                            chunk["metadata"],
                            ensure_ascii=False,
                            separators=(",", ":"),
                        ),
                    )
                    for chunk in chunks
                ],
            )


def delete_document_chunks(doc_id: str, database_path: Path | None = None) -> None:
    """Remove lexical chunk rows for a document; FTS5 triggers remove their terms."""
    with closing(_connect(database_path)) as connection:
        with connection:
            connection.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))


def search_lexical(
    query: str,
    limit: int,
    doc_ids: list[str] | None = None,
    file_types: list[str] | None = None,
    database_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Return BM25-ranked FTS5 chunks while applying document and type filters."""
    terms = re.findall(r"[^\W_]+", query, flags=re.UNICODE)
    if not terms or limit < 1 or doc_ids == [] or file_types == []:
        return []
    match_query = " OR ".join(f'"{term.replace(chr(34), chr(34) * 2)}"' for term in terms)

    conditions = ["chunks_fts MATCH ?", "documents.status = 'ready'"]
    parameters: list[Any] = [match_query]
    if doc_ids is not None:
        conditions.append(f"chunks.doc_id IN ({','.join('?' for _ in doc_ids)})")
        parameters.extend(doc_ids)
    if file_types is not None:
        conditions.append(f"chunks.file_type IN ({','.join('?' for _ in file_types)})")
        parameters.extend(file_types)
    parameters.append(limit)

    sql = f"""
        SELECT chunks.chunk_id, chunks.text, chunks.metadata_json,
               bm25(chunks_fts) AS lexical_score
        FROM chunks_fts
        JOIN chunks ON chunks.rowid = chunks_fts.rowid
        JOIN documents ON documents.doc_id = chunks.doc_id
        WHERE {' AND '.join(conditions)}
        ORDER BY lexical_score, chunks.chunk_id
        LIMIT ?
    """
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(sql, parameters).fetchall()
    return [
        {
            "id": row["chunk_id"],
            "text": row["text"],
            "metadata": json.loads(row["metadata_json"]),
            "lexical_score": float(row["lexical_score"]),
        }
        for row in rows
    ]
