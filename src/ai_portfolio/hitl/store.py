from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ai_portfolio.hitl.log import append_approved
from ai_portfolio.hitl.models import (
    ActionKind,
    Citation,
    HitlPendingNotFound,
    HitlValidationError,
)

DEFAULT_HITL_DB_PATH = Path(__file__).resolve().parents[3] / ".data" / "hitl.db"
DEFAULT_HITL_LOG_PATH = Path(__file__).resolve().parents[3] / ".data" / "hitl-log.md"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL CHECK (kind IN ('note', 'flag')),
    status TEXT NOT NULL CHECK (status IN ('waiting', 'approved')),
    question TEXT NOT NULL,
    body TEXT,
    citations TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);
"""


def _citations_to_json(citations: tuple[Citation, ...] | list[Citation] | None) -> str:
    pairs = citations or ()
    return json.dumps([[source, start, end] for source, start, end in pairs])


def _citations_from_json(raw: str) -> tuple[Citation, ...]:
    parsed = json.loads(raw)
    return tuple((str(item[0]), int(item[1]), int(item[2])) for item in parsed)


class HitlStore:
    """SQLite HITL store. Does not load sqlite_vec."""

    def __init__(
        self,
        db_path: str | Path = DEFAULT_HITL_DB_PATH,
        log_path: str | Path = DEFAULT_HITL_LOG_PATH,
    ) -> None:
        self.db_path = Path(db_path)
        self.log_path = Path(log_path)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _ensure_schema(self) -> None:
        conn = self._connect()
        try:
            conn.executescript(_SCHEMA)
            conn.commit()
        finally:
            conn.close()

    def waiting_count(self) -> int:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM actions WHERE status = 'waiting'"
            ).fetchone()
            return int(row["n"])
        finally:
            conn.close()

    def approved_rows(self) -> list[sqlite3.Row]:
        conn = self._connect()
        try:
            return list(conn.execute("SELECT * FROM actions WHERE status = 'approved' ORDER BY id"))
        finally:
            conn.close()

    def request(
        self,
        kind: ActionKind,
        question: str,
        body: str | None = None,
        citations: tuple[Citation, ...] | list[Citation] | None = None,
    ) -> int:
        if kind not in ("note", "flag"):
            raise HitlValidationError("kind must be note or flag")

        stripped_body = (body or "").strip()
        if kind == "note":
            if not stripped_body:
                raise HitlValidationError("note body must not be empty")
            stored_body = stripped_body
        else:
            stored_body = None

        conn = self._connect()
        try:
            conn.execute("DELETE FROM actions WHERE status = 'waiting'")
            cursor = conn.execute(
                """
                INSERT INTO actions (kind, status, question, body, citations)
                VALUES (?, 'waiting', ?, ?, ?)
                """,
                (kind, question, stored_body, _citations_to_json(citations)),
            )
            conn.commit()
            pending_id = cursor.lastrowid
            if pending_id is None:
                raise HitlValidationError("failed to create waiting action")
            return int(pending_id)
        finally:
            conn.close()

    def approve(self, pending_id: int) -> None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM actions WHERE id = ? AND status = 'waiting'",
                (pending_id,),
            ).fetchone()
            if row is None:
                raise HitlPendingNotFound(f"no waiting action with id {pending_id}")
            conn.execute(
                "UPDATE actions SET status = 'approved' WHERE id = ?",
                (pending_id,),
            )
            conn.commit()
            citations = _citations_from_json(row["citations"])
            append_approved(
                self.log_path,
                kind=row["kind"],
                question=row["question"],
                body=row["body"],
                citations=citations,
            )
        finally:
            conn.close()

    def reject(self, pending_id: int) -> None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT id FROM actions WHERE id = ? AND status = 'waiting'",
                (pending_id,),
            ).fetchone()
            if row is None:
                raise HitlPendingNotFound(f"no waiting action with id {pending_id}")
            conn.execute("DELETE FROM actions WHERE id = ?", (pending_id,))
            conn.commit()
        finally:
            conn.close()
