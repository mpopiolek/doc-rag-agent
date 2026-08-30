from __future__ import annotations

from pathlib import Path

from ai_portfolio.cited_answer import corpus_status
from ai_portfolio.retrieval.db import init_db
from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.retrieval.indexer import index_seed

SEED_DIR = Path(__file__).resolve().parents[2] / "data" / "seed"


def test_corpus_status_unavailable_when_db_missing(tmp_path: Path) -> None:
    assert corpus_status(db_path=tmp_path / "nope.db") == "unavailable"


def test_corpus_status_ready_when_indexed(tmp_path: Path) -> None:
    db_path = tmp_path / "retrieval.db"
    conn = init_db(db_path)
    try:
        index_seed(conn, SEED_DIR, MockEmbedder())
    finally:
        conn.close()
    assert corpus_status(db_path=db_path) == "ready"
