from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai_portfolio.cited_answer import MockCompleter
from ai_portfolio.retrieval.db import init_db
from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.retrieval.indexer import index_seed
from ai_portfolio.tracing import is_tracing_active
from ai_portfolio.web.app import create_app
from ai_portfolio.web.gate import TOKEN_ENV, TOKEN_QUERY

VALID_TOKEN = "phase1-tracing-secret"
GOLDEN_QUESTION = "Gdzie w systemie ustawiam status skierowania po przyjęciu pacjenta?"
GOLDEN_SOURCE = "procedura-status-skierowania.md"
SEED_DIR = Path(__file__).resolve().parents[2] / "data" / "seed"


@pytest.fixture
def indexed_db_path(tmp_path: Path) -> Path:
    db_path = tmp_path / "retrieval.db"
    conn = init_db(db_path)
    try:
        index_seed(conn, SEED_DIR, MockEmbedder())
    finally:
        conn.close()
    return db_path


def test_ask_unchanged_when_tracing_inactive(
    monkeypatch: pytest.MonkeyPatch, indexed_db_path: Path
) -> None:
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    monkeypatch.setenv(TOKEN_ENV, VALID_TOKEN)
    assert is_tracing_active() is False

    client = TestClient(
        create_app(
            completer=MockCompleter(),
            db_path=indexed_db_path,
            embedder=MockEmbedder(),
        )
    )
    response = client.post(
        "/ask",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"question": GOLDEN_QUESTION},
    )
    assert response.status_code == 200
    assert 'data-answer-kind="cited"' in response.text
    assert GOLDEN_SOURCE in response.text
    assert "Zapisz notatkę" in response.text
