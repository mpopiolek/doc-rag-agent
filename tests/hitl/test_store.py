from __future__ import annotations

from pathlib import Path

import pytest

from ai_portfolio.hitl import HitlPendingNotFound, HitlStore, HitlValidationError


def _store(tmp_path: Path) -> HitlStore:
    return HitlStore(tmp_path / "hitl.db", tmp_path / "hitl-log.md")


def test_approve_note_writes_sqlite_and_markdown(tmp_path: Path) -> None:
    store = _store(tmp_path)
    pending_id = store.request(
        "note",
        "Gdzie ustawiam status?",
        body="  zapisać status skierowania  ",
        citations=(("procedura.md", 10, 40),),
    )
    store.approve(pending_id)

    rows = store.approved_rows()
    assert len(rows) == 1
    assert rows[0]["kind"] == "note"
    assert rows[0]["status"] == "approved"
    assert rows[0]["question"] == "Gdzie ustawiam status?"
    assert rows[0]["body"] == "zapisać status skierowania"
    assert store.waiting_count() == 0

    log = (tmp_path / "hitl-log.md").read_text(encoding="utf-8")
    assert "Gdzie ustawiam status?" in log
    assert "zapisać status skierowania" in log
    assert "## note" in log
    assert "procedura.md 10-40" in log


def test_approve_flag_does_not_require_body(tmp_path: Path) -> None:
    store = _store(tmp_path)
    pending_id = store.request("flag", "nonsens kliniczny", body=None, citations=())
    store.approve(pending_id)

    rows = store.approved_rows()
    assert len(rows) == 1
    assert rows[0]["kind"] == "flag"
    assert rows[0]["body"] is None

    log = (tmp_path / "hitl-log.md").read_text(encoding="utf-8")
    assert "## flag" in log
    assert "nonsens kliniczny" in log
    assert "body:" not in log


def test_reject_leaves_no_approved_and_no_log(tmp_path: Path) -> None:
    store = _store(tmp_path)
    log_path = tmp_path / "hitl-log.md"
    pending_id = store.request("flag", "odrzuć to", citations=(("a.md", 0, 1),))
    store.reject(pending_id)

    assert store.approved_rows() == []
    assert store.waiting_count() == 0
    assert not log_path.exists()

    with pytest.raises(HitlPendingNotFound):
        store.reject(pending_id)
    with pytest.raises(HitlPendingNotFound):
        store.approve(pending_id)
    assert not log_path.exists()


def test_empty_note_body_does_not_create_waiting(tmp_path: Path) -> None:
    store = _store(tmp_path)
    with pytest.raises(HitlValidationError):
        store.request("note", "pytanie", body="   ")
    assert store.waiting_count() == 0
    assert store.approved_rows() == []


def test_second_request_replaces_waiting(tmp_path: Path) -> None:
    store = _store(tmp_path)
    first = store.request("note", "pierwsze", body="treść 1")
    second = store.request("flag", "drugie")
    assert store.waiting_count() == 1
    with pytest.raises(HitlPendingNotFound):
        store.approve(first)
    store.approve(second)
    rows = store.approved_rows()
    assert len(rows) == 1
    assert rows[0]["kind"] == "flag"
    assert rows[0]["question"] == "drugie"
