from __future__ import annotations

from pathlib import Path

import pytest

from ai_portfolio.retrieval.db import init_db
from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.retrieval.indexer import index_seed

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SEED_DIR = PROJECT_ROOT / "data" / "seed"
GOLDEN_SOURCE = "procedura-status-skierowania.md"
PRD_QUESTION = "Gdzie w systemie ustawiam status skierowania po przyjęciu pacjenta?"
NONSENSE_QUESTION = "qzxmwpv 99999 banana-kangaroo-unique"


@pytest.fixture
def indexed_db_path(tmp_path: Path) -> Path:
    db_path = tmp_path / "retrieval.db"
    conn = init_db(db_path)
    try:
        index_seed(conn, SEED_DIR, MockEmbedder())
    finally:
        conn.close()
    return db_path
