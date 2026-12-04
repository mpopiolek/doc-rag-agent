from __future__ import annotations

from collections.abc import Sequence

from ai_portfolio.cited_answer.grounding import has_ungrounded_identifiers
from ai_portfolio.cited_answer.models import AnswerResult
from ai_portfolio.eval.cases import Expect

# search_used: CallLog records the span name on enter (with_span), not on
# successful exit — so "search" means hybrid search was activated, not that
# it finished without error.


def score_cited_and_hits(result: AnswerResult, expect: Expect) -> int:
    if result.kind != expect.kind:
        return 0
    if expect.kind == "cited":
        if not result.hits:
            return 0
        if expect.must_cite_source is not None:
            if not any(hit.source == expect.must_cite_source for hit in result.hits):
                return 0
    return 1


def score_grounding(result: AnswerResult, expect: Expect) -> int:
    if not expect.require_grounded:
        return 1
    if result.kind != "cited":
        # empty / index_unavailable already refused (including grounding gate).
        return 1
    if has_ungrounded_identifiers(result.prose, result.hits):
        return 0
    return 1


def score_search_used(call_log: Sequence[str], expect: Expect) -> int:
    used = "search" in call_log
    return 1 if used == expect.require_search else 0


def score_case(
    result: AnswerResult,
    expect: Expect,
    call_log: Sequence[str],
) -> dict[str, int]:
    return {
        "cited_and_hits": score_cited_and_hits(result, expect),
        "grounding": score_grounding(result, expect),
        "search_used": score_search_used(call_log, expect),
    }
