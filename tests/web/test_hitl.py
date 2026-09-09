from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai_portfolio.cited_answer import MockCompleter
from ai_portfolio.hitl.store import HitlStore
from ai_portfolio.retrieval.db import init_db
from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.retrieval.indexer import index_seed
from ai_portfolio.web.app import UNAUTHORIZED_BODY, create_app
from ai_portfolio.web.gate import TOKEN_ENV, TOKEN_QUERY

VALID_TOKEN = "hitl-web-test-secret"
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
    tmp_path: Path,
    *,
    db_path: Path | None = None,
) -> TestClient:
    monkeypatch.setenv(TOKEN_ENV, VALID_TOKEN)
    return TestClient(
        create_app(
            completer=MockCompleter(),
            db_path=db_path,
            embedder=MockEmbedder(),
            hitl_db_path=tmp_path / "hitl.db",
            hitl_log_path=tmp_path / "hitl-log.md",
        )
    )


def _pending_id(html: str) -> str:
    match = re.search(r'name="pending_id" value="(\d+)"', html)
    assert match is not None
    return match.group(1)


def test_hitl_routes_require_token(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, indexed_db_path: Path
) -> None:
    client = _client(monkeypatch, tmp_path, db_path=indexed_db_path)
    for path in ("/hitl/request", "/hitl/approve", "/hitl/reject"):
        response = client.post(path, data={"kind": "flag", "question": "x"})
        assert response.status_code == 401
        assert response.text == UNAUTHORIZED_BODY


def test_cited_note_request_approve_writes_log(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, indexed_db_path: Path
) -> None:
    client = _client(monkeypatch, tmp_path, db_path=indexed_db_path)
    asked = client.post(
        "/ask",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"question": GOLDEN_QUESTION},
    )
    assert asked.status_code == 200
    assert 'data-hitl-state="idle"' in asked.text
    assert 'id="hitl-panel"' in asked.text
    assert GOLDEN_SOURCE in asked.text
    assert "Zapisz notatkę" in asked.text
    assert "Oznacz do przeglądu" in asked.text

    requested = client.post(
        "/hitl/request",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={
            "kind": "note",
            "question": GOLDEN_QUESTION,
            "body": "zapisać status skierowania",
            "source": GOLDEN_SOURCE,
            "start_char": "10",
            "end_char": "40",
        },
    )
    assert requested.status_code == 200
    assert 'data-hitl-state="waiting"' in requested.text
    log_path = tmp_path / "hitl-log.md"
    assert not log_path.exists()

    approved = client.post(
        "/hitl/approve",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"pending_id": _pending_id(requested.text)},
    )
    assert approved.status_code == 200
    assert 'data-hitl-state="approved"' in approved.text
    log = log_path.read_text(encoding="utf-8")
    assert GOLDEN_QUESTION in log
    assert "zapisać status skierowania" in log
    assert "## note" in log


def test_cited_flag_reject_keeps_note_button(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, indexed_db_path: Path
) -> None:
    client = _client(monkeypatch, tmp_path, db_path=indexed_db_path)
    asked = client.post(
        "/ask",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"question": GOLDEN_QUESTION},
    )
    assert "Zapisz notatkę" in asked.text
    requested = client.post(
        "/hitl/request",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={
            "kind": "flag",
            "question": GOLDEN_QUESTION,
            "allow_note": "1",
            "source": GOLDEN_SOURCE,
            "start_char": "10",
            "end_char": "40",
        },
    )
    rejected = client.post(
        "/hitl/reject",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={
            "pending_id": _pending_id(requested.text),
            "question": GOLDEN_QUESTION,
            "allow_note": "1",
            "source": GOLDEN_SOURCE,
            "start_char": "10",
            "end_char": "40",
        },
    )
    assert rejected.status_code == 200
    assert "Zapisz notatkę" in rejected.text
    assert "Oznacz do przeglądu" in rejected.text


def test_refuse_flag_reject_does_not_write_log(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, indexed_db_path: Path
) -> None:
    client = _client(monkeypatch, tmp_path, db_path=indexed_db_path)
    asked = client.post(
        "/ask",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"question": NONSENSE_QUESTION},
    )
    assert asked.status_code == 200
    assert 'data-answer-kind="empty"' in asked.text
    assert "nie wiem" in asked.text
    assert "citations" not in asked.text
    assert "citation-link" not in asked.text
    assert "data-source" not in asked.text
    assert 'data-hitl-state="idle"' in asked.text
    assert "Oznacz do przeglądu" in asked.text
    assert "Zapisz notatkę" not in asked.text
    assert "hitl-note-body" not in asked.text
    assert "Źródła:" not in asked.text

    requested = client.post(
        "/hitl/request",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={"kind": "flag", "question": NONSENSE_QUESTION, "body": ""},
    )
    assert requested.status_code == 200
    assert 'data-hitl-state="waiting"' in requested.text

    rejected = client.post(
        "/hitl/reject",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={
            "pending_id": _pending_id(requested.text),
            "question": NONSENSE_QUESTION,
        },
    )
    assert rejected.status_code == 200
    assert 'data-hitl-state="approved"' not in rejected.text
    assert 'data-hitl-state="rejected"' in rejected.text
    assert "Odrzucono" in rejected.text
    assert "Oznacz do przeglądu" in rejected.text
    assert "Zapisz notatkę" not in rejected.text
    assert not (tmp_path / "hitl-log.md").exists()


def test_empty_note_stays_idle_without_waiting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, indexed_db_path: Path
) -> None:
    client = _client(monkeypatch, tmp_path, db_path=indexed_db_path)
    response = client.post(
        "/hitl/request",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={
            "kind": "note",
            "question": GOLDEN_QUESTION,
            "body": "   ",
            "allow_note": "1",
            "source": GOLDEN_SOURCE,
            "start_char": "10",
            "end_char": "40",
        },
    )
    assert response.status_code == 200
    assert 'data-hitl-state="idle"' in response.text
    assert "Treść notatki nie może być pusta." in response.text
    assert 'data-hitl-state="waiting"' not in response.text
    assert not (tmp_path / "hitl-log.md").exists()


def test_approve_io_error_stays_idle_without_500(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, indexed_db_path: Path
) -> None:
    client = _client(monkeypatch, tmp_path, db_path=indexed_db_path)
    requested = client.post(
        "/hitl/request",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={
            "kind": "flag",
            "question": GOLDEN_QUESTION,
            "allow_note": "1",
            "source": GOLDEN_SOURCE,
            "start_char": "10",
            "end_char": "40",
        },
    )

    def boom(self: HitlStore, pending_id: int) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(HitlStore, "approve", boom)
    response = client.post(
        "/hitl/approve",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={
            "pending_id": _pending_id(requested.text),
            "question": GOLDEN_QUESTION,
            "allow_note": "1",
            "source": GOLDEN_SOURCE,
            "start_char": "10",
            "end_char": "40",
        },
    )
    assert response.status_code == 200
    assert 'data-hitl-state="idle"' in response.text
    assert "Nie udało się zapisać. Spróbuj ponownie." in response.text
    assert "Zapisz notatkę" in response.text
    assert not (tmp_path / "hitl-log.md").exists()


def test_stale_approve_keeps_note_button(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, indexed_db_path: Path
) -> None:
    client = _client(monkeypatch, tmp_path, db_path=indexed_db_path)
    response = client.post(
        "/hitl/approve",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={
            "pending_id": "99999",
            "question": GOLDEN_QUESTION,
            "allow_note": "1",
            "source": GOLDEN_SOURCE,
            "start_char": "10",
            "end_char": "40",
        },
    )
    assert response.status_code == 200
    assert 'data-hitl-state="idle"' in response.text
    assert "Brak oczekującej prośby do zatwierdzenia." in response.text
    assert "Zapisz notatkę" in response.text


def test_refuse_note_kind_stays_flag_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, indexed_db_path: Path
) -> None:
    client = _client(monkeypatch, tmp_path, db_path=indexed_db_path)
    response = client.post(
        "/hitl/request",
        params={TOKEN_QUERY: VALID_TOKEN},
        data={
            "kind": "note",
            "question": NONSENSE_QUESTION,
            "body": "nie powinno powstać waiting",
        },
    )
    assert response.status_code == 200
    assert 'data-hitl-state="idle"' in response.text
    assert 'data-hitl-state="waiting"' not in response.text
    assert "Na tej karcie można tylko oznaczyć do przeglądu." in response.text
    assert "Zapisz notatkę" not in response.text
    assert "hitl-note-body" not in response.text
    assert not (tmp_path / "hitl-log.md").exists()
