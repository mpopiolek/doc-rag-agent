from __future__ import annotations

from pathlib import Path

from ai_portfolio.retrieval.db import DEFAULT_DB_PATH, connect_ready_db
from ai_portfolio.retrieval.models import IndexNotReadyError

CorpusStatus = str


def corpus_status(*, db_path: str | Path | None = None) -> CorpusStatus:
    """Return ``ready`` or ``unavailable``. Never a document count."""
    path = DEFAULT_DB_PATH if db_path is None else db_path
    conn = None
    try:
        conn = connect_ready_db(path)
        return "ready"
    except IndexNotReadyError:
        return "unavailable"
    finally:
        if conn is not None:
            conn.close()
