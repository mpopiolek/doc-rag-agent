from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai_portfolio.web.app import UNAUTHORIZED_BODY, create_app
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


def test_matching_token_returns_200(client: TestClient) -> None:
    response = client.get("/", params={TOKEN_QUERY: VALID_TOKEN})
    assert response.status_code == 200


def test_web_package_does_not_import_retrieval() -> None:
    for path in WEB_DIR.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "ai_portfolio.retrieval" not in text
        assert "from ai_portfolio import retrieval" not in text
