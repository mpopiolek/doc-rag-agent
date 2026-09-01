from __future__ import annotations

from pathlib import Path

from ai_portfolio.cited_answer import (
    MockCompleter,
    answer_question,
    has_ungrounded_identifiers,
)
from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.retrieval.models import Hit

GOLDEN_SOURCE = "procedura-status-skierowania.md"
GOLDEN_FIELD = "ADM.PRZYJECIE.SKIER_STATUS"
GOLDEN_PATH = "Przyjęcie -> Skierowania -> Status"
PRD_QUESTION = "Gdzie w systemie ustawiam status skierowania po przyjęciu pacjenta?"
FAKE_FIELD = "ADM.FAKE.POLE"


def _hit_with(content: str) -> Hit:
    return Hit(
        source=GOLDEN_SOURCE,
        start_char=0,
        end_char=len(content),
        content=content,
        section="Ścieżka w systemie",
    )


def test_invented_adm_field_is_ungrounded() -> None:
    hits = (_hit_with(f"Ustaw {GOLDEN_FIELD} na ścieżce {GOLDEN_PATH}."),)
    assert has_ungrounded_identifiers(f"Kliknij {FAKE_FIELD}", hits)
    assert not has_ungrounded_identifiers(f"Ustaw {GOLDEN_FIELD}", hits)


def test_invented_menu_path_is_ungrounded() -> None:
    hits = (_hit_with(f"Ustaw {GOLDEN_FIELD} na ścieżce {GOLDEN_PATH}."),)
    assert has_ungrounded_identifiers("Idź Foo -> Bar -> Baz", hits)
    assert not has_ungrounded_identifiers(f"Ścieżka {GOLDEN_PATH}.", hits)


def test_invented_field_refuses_golden_question(indexed_db_path: Path) -> None:
    completer = MockCompleter(prose=f"Kliknij {FAKE_FIELD} i zapisz.")
    result = answer_question(
        PRD_QUESTION,
        completer=completer,
        embedder=MockEmbedder(),
        db_path=indexed_db_path,
    )
    assert result.kind == "empty"
    assert result.prose == ""
    assert completer.calls


def test_golden_field_in_prose_is_allowed_when_in_hits(indexed_db_path: Path) -> None:
    completer = MockCompleter(prose=f"Status ustawia się w polu {GOLDEN_FIELD}.")
    result = answer_question(
        PRD_QUESTION,
        completer=completer,
        embedder=MockEmbedder(),
        db_path=indexed_db_path,
    )
    assert result.kind == "cited"
    assert GOLDEN_FIELD in result.prose
    assert any(GOLDEN_FIELD in hit.content for hit in result.hits)
