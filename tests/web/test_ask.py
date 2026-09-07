from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from ai_portfolio.cited_answer import CompleterError, MockCompleter
from ai_portfolio.retrieval.db import init_db
from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.retrieval.indexer import index_seed
from ai_portfolio.retrieval.models import Hit
from ai_portfolio.web.app import UNAUTHORIZED_BODY, create_app
from ai_portfolio.web.gate import TOKEN_ENV, TOKEN_QUERY

VALID_TOKEN = "phase2-test-secret"
GOLDEN_QUESTION = "Gdzie w systemie ustawiam status skierowania po przyjęciu pacjenta?"
GOLDEN_SOURCE = "procedura-status-skierowania.md"
NONSENSE_QUESTION = "xyzzyplughxyzzy"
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


def _client(
    monkeypatch: pytest.MonkeyPatch,
    *,
    completer: MockCompleter | None = None,
    db_path: Path | None = None,
    embedder: object | None = None,
) -> tuple[TestClient, MockCompleter]:
    monkeypatch.setenv(TOKEN_ENV, VALID_TOKEN)
    mock = completer if completer is not None else MockCompleter()
    client = TestClient(
        create_app(
            completer=mock,
            db_path=db_path,
            embedder=MockEmbedder() if embedder is None else embedder,
        )
    )
    return client, mock


def test_ask_requires_token(monkeypatch: pytest.MonkeyPatch, indexed_db_path: Path) -> None:
    client, _ = _client(monkeypatch, db_path=indexed_db_path)
    response = client.post("/ask", data={"question": GOLDEN_QUESTION})
    assert response.status_code == 401
    assert response.text == UNAUTHORIZED_BODY


def test_empty_question_is_200_without_completer(
    monkeypatch: pytest.MonkeyPatch, indexed_db_path: Path
) -> None:
    client, completer = _client(monkeypatch, db_path=indexed_db_path)
    response = client.post("/ask", params={TOKEN_QUERY: VALID_TOKEN}, data={"question": "  "})
    assert response.status_code == 200
    assert "Podaj treść pytania" in response.text
    assert completer.calls == []
    assert 'class="answer-card"' not in response.text
    assert "data-hitl-state" not in response.text
    assert 'id="hitl-panel"' not in response.text


def test_golden_question_card_contains_source(
    monkeypatch: pytest.MonkeyPatch, indexed_db_path: Path
) -> None:
    client, completer = _client(monkeypatch, db_path=indexed_db_path)
    response = client.post(
        "/ask",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"question": GOLDEN_QUESTION},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert 'data-answer-kind="cited"' in response.text
    assert GOLDEN_SOURCE in response.text
    assert completer.prose in response.text
    assert "Zapisz notatkę" in response.text
    assert "Oznacz do przeglądu" in response.text
    assert "Źródła:" in response.text
    assert 'id="hitl-note-body"' in response.text
    assert 'data-prefill="' in response.text
    assert 'data-source="' in response.text
    assert "data-start-char=" in response.text
    assert "data-end-char=" in response.text
    assert "dokumentów" not in response.text.lower()


def test_nonsense_refuses_without_completer(
    monkeypatch: pytest.MonkeyPatch, indexed_db_path: Path
) -> None:
    client, completer = _client(monkeypatch, db_path=indexed_db_path)
    response = client.post(
        "/ask",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"question": NONSENSE_QUESTION},
    )
    assert response.status_code == 200
    assert '<article class="answer-card" data-answer-kind="empty">' in response.text
    assert 'class="answer-card"' in response.text
    assert 'data-answer-kind="empty"' in response.text
    assert "nie wiem" in response.text
    assert "Zapisz notatkę" not in response.text
    assert "Oznacz do przeglądu" in response.text
    assert 'data-answer-kind="cited"' not in response.text
    assert 'data-answer-kind="index-unavailable"' not in response.text
    assert "citations" not in response.text
    assert "citation-link" not in response.text
    assert "data-source" not in response.text
    assert completer.calls == []


def test_missing_index_is_not_refusal(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    client, completer = _client(monkeypatch, db_path=tmp_path / "missing.db")
    response = client.post(
        "/ask",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"question": GOLDEN_QUESTION},
    )
    assert response.status_code == 200
    assert 'data-answer-kind="index-unavailable"' in response.text
    assert "korpus niedostępny" in response.text
    assert 'data-answer-kind="empty"' not in response.text
    assert "nie wiem" not in response.text.lower()
    assert completer.calls == []
    assert 'class="answer-card"' not in response.text
    assert "data-hitl-state" not in response.text
    assert 'id="hitl-panel"' not in response.text


def test_completer_error_is_not_refusal(
    monkeypatch: pytest.MonkeyPatch, indexed_db_path: Path
) -> None:
    class BoomCompleter:
        def complete(self, question: str, hits: tuple[Hit, ...]) -> str:
            raise CompleterError("network down")

    monkeypatch.setenv(TOKEN_ENV, VALID_TOKEN)
    client = TestClient(
        create_app(
            completer=BoomCompleter(),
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
    assert 'data-answer-kind="completer-failed"' in response.text
    assert "nie udało się złożyć odpowiedzi" in response.text
    assert 'data-answer-kind="empty"' not in response.text
    assert "nie wiem" not in response.text.lower()
    assert "Traceback" not in response.text
    assert 'class="answer-card"' not in response.text
    assert "data-hitl-state" not in response.text
    assert 'id="hitl-panel"' not in response.text


def test_mock_embedder_does_not_hit_network_when_api_key_set(
    monkeypatch: pytest.MonkeyPatch, indexed_db_path: Path
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    original_post = httpx.Client.post

    def guarded(self: httpx.Client, url: object, *args: object, **kwargs: object) -> object:
        lowered = str(url).lower()
        if "api.openai.com" in lowered or "openrouter.ai" in lowered:
            raise AssertionError("LLM HTTP must not be called")
        return original_post(self, url, *args, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", guarded)
    client, _ = _client(monkeypatch, db_path=indexed_db_path)
    response = client.post(
        "/ask",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"question": GOLDEN_QUESTION},
    )
    assert response.status_code == 200
    assert GOLDEN_SOURCE in response.text
