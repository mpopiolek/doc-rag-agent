from __future__ import annotations

import sqlite3
from pathlib import Path

import sqlite_vec

from ai_portfolio.retrieval.models import IndexNotReadyError

EMBEDDING_DIM = 1536
DEFAULT_DB_PATH = Path(__file__).resolve().parents[3] / ".data" / "retrieval.db"


def _configure_connection(conn: sqlite3.Connection) -> None:
    conn.row_factory = sqlite3.Row
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.commit()


def require_ready(conn: sqlite3.Connection) -> None:
    try:
        count = conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()["n"]
    except sqlite3.OperationalError as exc:
        raise IndexNotReadyError("Retrieval index is not ready") from exc
    if count == 0:
        raise IndexNotReadyError("Retrieval index is not ready")


def connect_ready_db(db_path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open an existing index. Does not create a missing database file."""
    path = Path(db_path)
    if not path.is_file():
        raise IndexNotReadyError("Retrieval index is not ready")

    conn = sqlite3.connect(str(path), check_same_thread=False)
    _configure_connection(conn)
    try:
        require_ready(conn)
    except IndexNotReadyError:
        conn.close()
        raise
    return conn


def init_db(db_path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open or create the SQLite index with FTS5, sqlite-vec, and chunk offsets."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(path), check_same_thread=False)
    _configure_connection(conn)

    conn.executescript(
        f"""
        CREATE TABLE IF NOT EXISTS documents (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            source      TEXT NOT NULL UNIQUE,
            content     TEXT NOT NULL,
            hash        TEXT NOT NULL,
            indexed_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS chunks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            content     TEXT NOT NULL,
            chunk_index INTEGER NOT NULL,
            start_char  INTEGER NOT NULL,
            end_char    INTEGER NOT NULL,
            section     TEXT,
            chars       INTEGER NOT NULL
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
            content,
            content='chunks',
            content_rowid='id'
        );

        CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
            INSERT INTO chunks_fts(rowid, content) VALUES (new.id, new.content);
        END;

        CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
            INSERT INTO chunks_fts(chunks_fts, rowid, content)
            VALUES ('delete', old.id, old.content);
        END;

        CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE ON chunks BEGIN
            INSERT INTO chunks_fts(chunks_fts, rowid, content)
            VALUES ('delete', old.id, old.content);
            INSERT INTO chunks_fts(rowid, content) VALUES (new.id, new.content);
        END;

        CREATE VIRTUAL TABLE IF NOT EXISTS chunks_vec USING vec0(
            chunk_id INTEGER PRIMARY KEY,
            embedding float[{EMBEDDING_DIM}]
        );
        """
    )
    conn.commit()
    return conn
