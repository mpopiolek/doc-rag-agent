from __future__ import annotations

from pathlib import Path

from ai_portfolio.cited_answer import MockCompleter, answer_question
from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.tracing import begin_call_log, clear_call_log, get_call_log

GOLDEN_SOURCE = "procedura-status-skierowania.md"
PRD_QUESTION = "Gdzie w systemie ustawiam status skierowania po przyjęciu pacjenta?"
NONSENSE_QUESTION = "xyzzyplughxyzzy"


def test_golden_question_returns_cited_hits(indexed_db_path: Path) -> None:
    completer = MockCompleter()
    result = answer_question(
        PRD_QUESTION,
        completer=completer,
        embedder=MockEmbedder(),
        db_path=indexed_db_path,
    )
    assert result.kind == "cited"
    assert 1 <= len(result.hits) <= 3
    assert any(hit.source == GOLDEN_SOURCE for hit in result.hits)
    assert completer.calls
    assert result.prose == completer.prose


def test_caps_hits_at_three(indexed_db_path: Path) -> None:
    completer = MockCompleter()
    result = answer_question(
        PRD_QUESTION,
        completer=completer,
        embedder=MockEmbedder(),
        db_path=indexed_db_path,
    )
    assert result.kind == "cited"
    assert 1 <= len(result.hits) <= 3


def test_nonsense_returns_empty_without_completer(indexed_db_path: Path) -> None:
    completer = MockCompleter()
    result = answer_question(
        NONSENSE_QUESTION,
        completer=completer,
        embedder=MockEmbedder(),
        db_path=indexed_db_path,
    )
    assert result.kind == "empty"
    assert result.hits == ()
    assert completer.calls == []


def test_missing_index_is_unavailable(tmp_path: Path) -> None:
    completer = MockCompleter()
    result = answer_question(
        PRD_QUESTION,
        completer=completer,
        embedder=MockEmbedder(),
        db_path=tmp_path / "missing.db",
    )
    assert result.kind == "index_unavailable"
    assert completer.calls == []


def test_call_log_contains_search_on_cited_path(indexed_db_path: Path) -> None:
    begin_call_log()
    try:
        completer = MockCompleter()
        result = answer_question(
            PRD_QUESTION,
            completer=completer,
            embedder=MockEmbedder(),
            db_path=indexed_db_path,
        )
        assert result.kind == "cited"
        log = get_call_log()
        assert "search_fts.gate" in log
        assert "search" in log
        assert "complete" in log
        assert log.index("search_fts.gate") < log.index("search") < log.index(
            "complete"
        )
    finally:
        clear_call_log()


def test_call_log_omits_search_on_early_empty(indexed_db_path: Path) -> None:
    begin_call_log()
    try:
        completer = MockCompleter()
        result = answer_question(
            NONSENSE_QUESTION,
            completer=completer,
            embedder=MockEmbedder(),
            db_path=indexed_db_path,
        )
        assert result.kind == "empty"
        assert completer.calls == []
        log = get_call_log()
        assert "search_fts.gate" in log
        assert "search" not in log
        assert "complete" not in log
    finally:
        clear_call_log()
