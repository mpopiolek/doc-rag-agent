from __future__ import annotations

import re
from html import unescape
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai_portfolio.cited_answer import MockCompleter
from ai_portfolio.retrieval.db import init_db
from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.retrieval.indexer import index_seed
from ai_portfolio.retrieval.search import read, read_document
from ai_portfolio.web.app import UNAUTHORIZED_BODY, create_app
from ai_portfolio.web.gate import TOKEN_ENV, TOKEN_QUERY

VALID_TOKEN = "phase3-test-secret"
GOLDEN_SOURCE = "procedura-status-skierowania.md"
FIELD_ANCHOR = "ADM.PRZYJECIE.SKIER_STATUS"
FAKE_FIELD = "ADM.FAKE.POLE"
GOLDEN_QUESTION = "Gdzie w systemie ustawiam status skierowania po przyjęciu pacjenta?"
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


def test_overlay_uses_injected_seed_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    seed_dir = tmp_path / "seed"
    seed_dir.mkdir()
    (seed_dir / "only-in-tmp.md").write_text("hello mark", encoding="utf-8")
    monkeypatch.setenv(TOKEN_ENV, VALID_TOKEN)
    client = TestClient(create_app(seed_dir=seed_dir))
    response = client.get(
        "/source",
        params={
            TOKEN_QUERY: VALID_TOKEN,
            "source": "only-in-tmp.md",
            "start_char": 6,
            "end_char": 10,
        },
    )
    assert response.status_code == 200
    marked = re.search(r"<mark>(.*?)</mark>", response.text, re.DOTALL)
    assert marked is not None
    assert unescape(marked.group(1)) == "mark"


def _client(
    monkeypatch: pytest.MonkeyPatch,
    *,
    completer: MockCompleter | None = None,
    db_path: Path | None = None,
) -> TestClient:
    monkeypatch.setenv(TOKEN_ENV, VALID_TOKEN)
    return TestClient(
        create_app(
            completer=completer if completer is not None else MockCompleter(),
            db_path=db_path,
            embedder=MockEmbedder(),
        )
    )


def test_source_requires_token(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(monkeypatch)
    response = client.get(
        "/source",
        params={"source": GOLDEN_SOURCE, "start_char": 0, "end_char": 1},
    )
    assert response.status_code == 401
    assert response.text == UNAUTHORIZED_BODY


def test_overlay_mark_matches_read_and_document_slice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = read_document(GOLDEN_SOURCE, seed_dir=SEED_DIR)
    start = document.index(FIELD_ANCHOR)
    end = start + len(FIELD_ANCHOR)
    excerpt = read(GOLDEN_SOURCE, start, end, seed_dir=SEED_DIR)
    assert document[start:end] == excerpt

    client = _client(monkeypatch)
    response = client.get(
        "/source",
        params={
            TOKEN_QUERY: VALID_TOKEN,
            "source": GOLDEN_SOURCE,
            "start_char": start,
            "end_char": end,
        },
    )
    assert response.status_code == 200
    assert GOLDEN_SOURCE in response.text
    marked = re.search(r"<mark>(.*?)</mark>", response.text, re.DOTALL)
    assert marked is not None
    assert unescape(marked.group(1)) == excerpt


def test_missing_source_is_404_without_disk_path(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(monkeypatch)
    response = client.get(
        "/source",
        params={
            TOKEN_QUERY: VALID_TOKEN,
            "source": "nie-ma-takiego.md",
            "start_char": 0,
            "end_char": 4,
        },
    )
    assert response.status_code == 404
    assert response.text == "Nie znaleziono źródła"
    assert ":\\" not in response.text
    assert str(SEED_DIR) not in response.text


def test_range_past_end_is_400(monkeypatch: pytest.MonkeyPatch) -> None:
    document = read_document(GOLDEN_SOURCE, seed_dir=SEED_DIR)
    client = _client(monkeypatch)
    response = client.get(
        "/source",
        params={
            TOKEN_QUERY: VALID_TOKEN,
            "source": GOLDEN_SOURCE,
            "start_char": 0,
            "end_char": len(document) + 1,
        },
    )
    assert response.status_code == 400
    assert response.text == "Nieprawidłowy zakres"
    assert str(SEED_DIR) not in response.text


def test_invented_field_ask_is_refusal_html(
    monkeypatch: pytest.MonkeyPatch, indexed_db_path: Path
) -> None:
    client = _client(
        monkeypatch,
        completer=MockCompleter(prose=f"Kliknij {FAKE_FIELD}"),
        db_path=indexed_db_path,
    )
    response = client.post(
        "/ask",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"question": GOLDEN_QUESTION},
    )
    assert response.status_code == 200
    assert '<article class="answer-card" data-answer-kind="empty">' in response.text
    assert 'class="answer-card"' in response.text
    assert 'data-answer-kind="empty"' in response.text
    assert FAKE_FIELD not in response.text
    assert "nie wiem" in response.text
    assert 'data-answer-kind="cited"' not in response.text
    assert "citations" not in response.text
    assert "citation-link" not in response.text
    assert "data-source" not in response.text


def test_grounded_field_may_appear_on_card(
    monkeypatch: pytest.MonkeyPatch, indexed_db_path: Path
) -> None:
    client = _client(
        monkeypatch,
        completer=MockCompleter(prose=f"Ustaw {FIELD_ANCHOR}"),
        db_path=indexed_db_path,
    )
    response = client.post(
        "/ask",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"question": GOLDEN_QUESTION},
    )
    assert response.status_code == 200
    assert 'data-answer-kind="cited"' in response.text
    assert FIELD_ANCHOR in response.text
    assert f'hx-get="/source?token={VALID_TOKEN}' in response.text
    assert GOLDEN_SOURCE in response.text
