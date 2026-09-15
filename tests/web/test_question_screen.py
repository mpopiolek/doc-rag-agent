from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai_portfolio.retrieval.db import init_db
from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.retrieval.indexer import index_seed
from ai_portfolio.web.app import UNAUTHORIZED_BODY, create_app
from ai_portfolio.web.gate import TOKEN_ENV, TOKEN_QUERY

VALID_TOKEN = "phase1-test-secret"
GOLDEN_QUESTION = "Gdzie w systemie ustawiam status skierowania po przyjęciu pacjenta?"
SEED_DIR = Path(__file__).resolve().parents[2] / "data" / "seed"


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv(TOKEN_ENV, VALID_TOKEN)
    return TestClient(create_app())


def test_ready_status_has_no_document_count(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv(TOKEN_ENV, VALID_TOKEN)
    db_path = tmp_path / "retrieval.db"
    conn = init_db(db_path)
    try:
        index_seed(conn, SEED_DIR, MockEmbedder())
    finally:
        conn.close()

    client = TestClient(create_app(db_path=db_path))
    response = client.get("/", params={TOKEN_QUERY: VALID_TOKEN})
    assert response.status_code == 200
    assert "korpus seed gotowy" in response.text
    assert 'data-corpus-status="ready"' in response.text
    assert "dokument" not in response.text.lower()


def test_unavailable_status_when_index_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv(TOKEN_ENV, VALID_TOKEN)
    client = TestClient(create_app(db_path=tmp_path / "missing.db"))
    response = client.get("/", params={TOKEN_QUERY: VALID_TOKEN})
    assert response.status_code == 200
    assert "korpus niedostępny" in response.text
    assert "nie wiem" not in response.text.lower()


def test_ask_requires_token(client: TestClient) -> None:
    response = client.post("/ask")
    assert response.status_code == 401
    assert response.text == UNAUTHORIZED_BODY


def test_ask_with_token_accepts_form_post(client: TestClient) -> None:
    response = client.post("/ask", params={TOKEN_QUERY: VALID_TOKEN}, data={"question": ""})
    assert response.status_code == 200
    assert "Podaj treść pytania" in response.text


def test_form_posts_ask_with_token_query(client: TestClient) -> None:
    response = client.get("/", params={TOKEN_QUERY: VALID_TOKEN})
    html = response.text
    assert f'hx-post="/ask?token={VALID_TOKEN}"' in html
    assert f'action="/ask?token={VALID_TOKEN}"' in html
    assert 'hx-disabled-elt="find button[type=\'submit\']"' in html
    assert 'hx-sync="this:drop"' in html
    assert GOLDEN_QUESTION in html
    assert 'id="preset-question"' in html
    assert "Gotowe pytania z dyżuru" in html
    assert "Gdzie w HIS zaznaczam zgodę świadomą przed badaniem?" in html
    assert "xyzzyplughxyzzy" in html
    assert 'id="clear-question"' in html
    assert "Wyczyść" in html
    assert "#question { flex: 1;" in html
