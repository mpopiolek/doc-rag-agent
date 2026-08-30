from __future__ import annotations

from pathlib import Path

from ai_portfolio.cited_answer import MockCompleter, answer_question
from ai_portfolio.retrieval.embeddings import MockEmbedder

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
