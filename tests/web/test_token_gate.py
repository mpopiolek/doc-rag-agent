from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai_portfolio.web.app import PLACEHOLDER_MARKER, UNAUTHORIZED_BODY, create_app
from ai_portfolio.web.gate import TOKEN_ENV, TOKEN_QUERY

VALID_TOKEN = "phase1-test-secret"
WEB_DIR = Path(__file__).resolve().parents[2] / "src" / "ai_portfolio" / "web"


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv(TOKEN_ENV, VALID_TOKEN)
    return TestClient(create_app())


def test_missing_query_returns_401(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 401
    assert response.text == UNAUTHORIZED_BODY
    assert VALID_TOKEN not in response.text


def test_wrong_token_returns_401(client: TestClient) -> None:
    response = client.get("/", params={TOKEN_QUERY: "not-the-secret"})
    assert response.status_code == 401
    assert response.text == UNAUTHORIZED_BODY
    assert VALID_TOKEN not in response.text


def test_empty_env_returns_401(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(TOKEN_ENV, "")
    client = TestClient(create_app())
    response = client.get("/", params={TOKEN_QUERY: VALID_TOKEN})
    assert response.status_code == 401
    assert response.text == UNAUTHORIZED_BODY
    assert VALID_TOKEN not in response.text


GOLDEN_QUESTION = "Gdzie w systemie ustawiam status skierowania po przyjęciu pacjenta?"


def test_matching_token_returns_question_screen(client: TestClient) -> None:
    response = client.get("/", params={TOKEN_QUERY: VALID_TOKEN})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert PLACEHOLDER_MARKER in response.text
    lowered = response.text.lower()
    assert "<form" in lowered
    assert 'type="submit"' in lowered
    assert GOLDEN_QUESTION in response.text
    assert "korpus seed gotowy" in response.text or "korpus niedostępny" in response.text
    assert "session-history" in response.text


def test_web_package_does_not_import_retrieval() -> None:
    for path in WEB_DIR.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "ai_portfolio.retrieval" not in text
        assert "from ai_portfolio import retrieval" not in text
