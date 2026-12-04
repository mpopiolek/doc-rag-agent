from __future__ import annotations

import json
from pathlib import Path

import pytest

from ai_portfolio.eval.cases import (
    Case,
    DatasetError,
    Expect,
    cases_for_mode,
    load_cases,
    validate_cases,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET = PROJECT_ROOT / "evals" / "cited-answer.cases.json"


def test_project_dataset_loads_and_validates() -> None:
    cases = load_cases(DATASET)
    assert 10 <= len(cases) <= 20
    assert all(case.question for case in cases)
    ungrounded = next(c for c in cases if c.id == "cite-skier-ungrounded")
    assert ungrounded.mock_only is True
    live = cases_for_mode(cases, "live")
    assert all(not c.mock_only for c in live)
    assert len(live) == len(cases) - 1
    assert len(cases_for_mode(cases, "mock")) == len(cases)


def test_validate_rejects_too_few() -> None:
    cases = [
        Case(id="a", question="q", expect=Expect(kind="empty", require_search=False))
    ]
    with pytest.raises(DatasetError, match="10-20"):
        validate_cases(cases)


def test_validate_rejects_duplicate_ids() -> None:
    expect = Expect(kind="empty", require_search=False)
    cases = [
        Case(id="dup", question="q1", expect=expect),
        Case(id="dup", question="q2", expect=expect),
    ]
    # Bypass load_cases size check by padding then duplicating via validate only
    padded = [
        Case(id=f"id-{i}", question=f"q{i}", expect=expect) for i in range(9)
    ] + cases
    with pytest.raises(DatasetError, match="unique"):
        validate_cases(padded)


def test_load_rejects_bad_json(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{not-json", encoding="utf-8")
    with pytest.raises(DatasetError, match="valid JSON"):
        load_cases(path)


def test_load_rejects_missing_kind(tmp_path: Path) -> None:
    path = tmp_path / "cases.json"
    path.write_text(
        json.dumps(
            [
                {
                    "id": f"c{i}",
                    "question": "hello world",
                    "expect": {"require_search": False},
                }
                for i in range(10)
            ]
        ),
        encoding="utf-8",
    )
    with pytest.raises(DatasetError, match="kind"):
        load_cases(path)
