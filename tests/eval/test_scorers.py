from __future__ import annotations

from ai_portfolio.cited_answer.models import AnswerResult
from ai_portfolio.eval.cases import Expect
from ai_portfolio.eval.scorers import (
    score_case,
    score_cited_and_hits,
    score_grounding,
    score_search_used,
)
from ai_portfolio.retrieval.models import Hit

HIT = Hit(
    source="procedura-status-skierowania.md",
    content="Pole ADM.PRZYJECIE.SKIER_STATUS na Przyjęcie -> Skierowania -> Status.",
    start_char=0,
    end_char=60,
    section="",
)


def test_cited_and_hits_requires_source_when_set() -> None:
    expect = Expect(
        kind="cited",
        require_search=True,
        must_cite_source="procedura-status-skierowania.md",
    )
    ok = AnswerResult(kind="cited", prose="ok", hits=(HIT,))
    assert score_cited_and_hits(ok, expect) == 1
    wrong = AnswerResult(
        kind="cited",
        prose="ok",
        hits=(Hit(source="other.md", content="x", start_char=0, end_char=1, section=""),),
    )
    assert score_cited_and_hits(wrong, expect) == 0


def test_cited_and_hits_empty_path() -> None:
    expect = Expect(kind="empty", require_search=False)
    assert score_cited_and_hits(AnswerResult(kind="empty"), expect) == 1
    assert score_cited_and_hits(AnswerResult(kind="cited", hits=(HIT,)), expect) == 0


def test_grounding_flags_ungrounded_adm() -> None:
    expect = Expect(kind="cited", require_search=True, require_grounded=True)
    bad = AnswerResult(
        kind="cited",
        prose="Ustaw ADM.FAKE.FIELD i idź Menu -> Inne.",
        hits=(HIT,),
    )
    assert score_grounding(bad, expect) == 0
    good = AnswerResult(
        kind="cited",
        prose="Ustaw ADM.PRZYJECIE.SKIER_STATUS na Przyjęcie -> Skierowania -> Status.",
        hits=(HIT,),
    )
    assert score_grounding(good, expect) == 1


def test_search_used_matches_expect() -> None:
    expect_search = Expect(kind="cited", require_search=True)
    expect_none = Expect(kind="empty", require_search=False)
    assert score_search_used(["search_fts.gate", "search", "complete"], expect_search) == 1
    assert score_search_used(["search_fts.gate"], expect_search) == 0
    assert score_search_used(["search_fts.gate"], expect_none) == 1
    assert score_search_used(["search_fts.gate", "search"], expect_none) == 0


def test_score_case_bundle() -> None:
    expect = Expect(
        kind="cited",
        require_search=True,
        require_grounded=True,
        must_cite_source="procedura-status-skierowania.md",
    )
    result = AnswerResult(kind="cited", prose="ok", hits=(HIT,))
    scores = score_case(result, expect, ["search_fts.gate", "search", "complete"])
    assert scores == {"cited_and_hits": 1, "grounding": 1, "search_used": 1}
