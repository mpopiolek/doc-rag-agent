from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

AnswerKindExpect = Literal["cited", "empty"]

MIN_CASES = 10
MAX_CASES = 20


@dataclass(frozen=True)
class Expect:
    kind: AnswerKindExpect
    require_search: bool
    require_grounded: bool = True
    must_cite_source: str | None = None


@dataclass(frozen=True)
class Case:
    id: str
    question: str
    expect: Expect
    mock_prose: str | None = None
    mock_only: bool = False


class DatasetError(ValueError):
    """Raised when the eval dataset fails schema or size checks."""


def _require_mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise DatasetError(f"{label} must be an object")
    return value


def _parse_expect(raw: dict[str, Any], case_id: str) -> Expect:
    kind = raw.get("kind")
    if kind not in ("cited", "empty"):
        raise DatasetError(f"case {case_id}: expect.kind must be 'cited' or 'empty'")
    if "require_search" not in raw or not isinstance(raw["require_search"], bool):
        raise DatasetError(f"case {case_id}: expect.require_search must be a bool")
    require_grounded = raw.get("require_grounded", True)
    if not isinstance(require_grounded, bool):
        raise DatasetError(f"case {case_id}: expect.require_grounded must be a bool")
    must_cite_source = raw.get("must_cite_source")
    if must_cite_source is not None and not isinstance(must_cite_source, str):
        raise DatasetError(f"case {case_id}: expect.must_cite_source must be a string")
    if kind == "cited" and not must_cite_source:
        # Optional per plan, but helpful when present; allow omit.
        pass
    return Expect(
        kind=kind,
        require_search=raw["require_search"],
        require_grounded=require_grounded,
        must_cite_source=must_cite_source,
    )


def _parse_case(raw: Any, index: int) -> Case:
    obj = _require_mapping(raw, f"cases[{index}]")
    case_id = obj.get("id")
    if not isinstance(case_id, str) or not case_id.strip():
        raise DatasetError(f"cases[{index}]: id must be a non-empty string")
    question = obj.get("question")
    if not isinstance(question, str) or not question.strip():
        raise DatasetError(f"case {case_id}: question must be a non-empty string")
    expect_raw = _require_mapping(obj.get("expect"), f"case {case_id}.expect")
    mock_prose = obj.get("mock_prose")
    if mock_prose is not None and not isinstance(mock_prose, str):
        raise DatasetError(f"case {case_id}: mock_prose must be a string when set")
    mock_only = obj.get("mock_only", False)
    if not isinstance(mock_only, bool):
        raise DatasetError(f"case {case_id}: mock_only must be a bool when set")
    return Case(
        id=case_id.strip(),
        question=question.strip(),
        expect=_parse_expect(expect_raw, case_id),
        mock_prose=mock_prose,
        mock_only=mock_only,
    )


def load_cases(path: str | Path) -> list[Case]:
    """Load and validate a JSON list of eval cases."""
    file_path = Path(path)
    try:
        payload = json.loads(file_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise DatasetError(f"dataset not found: {file_path}") from exc
    except json.JSONDecodeError as exc:
        raise DatasetError(f"dataset is not valid JSON: {file_path}") from exc

    if not isinstance(payload, list):
        raise DatasetError("dataset root must be a JSON array")

    cases = [_parse_case(item, i) for i, item in enumerate(payload)]
    validate_cases(cases)
    return cases


def validate_cases(cases: list[Case]) -> None:
    """Enforce FR-010 size band and unique ids."""
    n = len(cases)
    if n < MIN_CASES or n > MAX_CASES:
        raise DatasetError(
            f"dataset must have {MIN_CASES}-{MAX_CASES} cases, got {n}"
        )
    ids = [case.id for case in cases]
    if len(set(ids)) != len(ids):
        raise DatasetError("dataset case ids must be unique")


def cases_for_mode(cases: list[Case], mode: str) -> list[Case]:
    """Drop mock-only cases when running live (they rely on mock_prose)."""
    if mode == "mock":
        return list(cases)
    return [case for case in cases if not case.mock_only]
