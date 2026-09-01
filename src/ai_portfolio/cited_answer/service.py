from __future__ import annotations

import sqlite3
from pathlib import Path

from ai_portfolio.cited_answer.completer import Completer
from ai_portfolio.cited_answer.grounding import has_ungrounded_identifiers
from ai_portfolio.cited_answer.models import AnswerResult
from ai_portfolio.retrieval.db import DEFAULT_DB_PATH, connect_ready_db, require_ready
from ai_portfolio.retrieval.embeddings import Embedder, OpenAIEmbedder
from ai_portfolio.retrieval.models import IndexNotReadyError
from ai_portfolio.retrieval.search import search, search_fts

CARD_HIT_LIMIT = 3


def answer_question(
    question: str,
    *,
    completer: Completer,
    embedder: Embedder | None = None,
    db_path: str | Path | None = None,
    conn: sqlite3.Connection | None = None,
) -> AnswerResult:
    """Retrieve up to 3 hits, then complete prose. Never returns a document count.

    Empty FTS is treated as no hits even when vector nearest-neighbors exist, so a
    nonsense question on a tiny seed index refuses instead of citing an unrelated chunk.
    """
    active_embedder = embedder if embedder is not None else OpenAIEmbedder()
    owns_conn = conn is None
    active_conn = conn
    try:
        if owns_conn:
            active_conn = connect_ready_db(db_path or DEFAULT_DB_PATH)
        else:
            require_ready(active_conn)

        if not search_fts(active_conn, question, limit=1):
            return AnswerResult(kind="empty")

        hits = search(
            question,
            limit=CARD_HIT_LIMIT,
            embedder=active_embedder,
            conn=active_conn,
        )
    except IndexNotReadyError:
        return AnswerResult(kind="index_unavailable")
    finally:
        if owns_conn and active_conn is not None:
            active_conn.close()

    capped = tuple(hits[:CARD_HIT_LIMIT])
    if not capped:
        return AnswerResult(kind="empty")

    prose = completer.complete(question, capped)
    if has_ungrounded_identifiers(prose, capped):
        return AnswerResult(kind="empty")
    return AnswerResult(kind="cited", prose=prose, hits=capped)
