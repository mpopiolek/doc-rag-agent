from __future__ import annotations

from pathlib import Path

from ai_portfolio.eval.cases import load_cases
from ai_portfolio.eval.runner import build_mock_index, format_report, run_eval
from ai_portfolio.eval_cli import main

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET = PROJECT_ROOT / "evals" / "cited-answer.cases.json"
SEED_DIR = PROJECT_ROOT / "data" / "seed"


def test_mock_eval_passes_on_seed(tmp_path: Path) -> None:
    cases = load_cases(DATASET)
    db_path = build_mock_index(SEED_DIR, tmp_path / "retrieval.db")
    report = run_eval(cases, db_path=db_path, concurrency=2, mode="mock")
    text = format_report(report)
    assert "cite=" in text
    assert "grounding=" in text
    assert "search-used=" in text
    assert report.passed, text


def test_cli_mock_yes_exits_zero() -> None:
    assert main(["--mode", "mock", "--yes"]) == 0


def test_cli_requires_yes() -> None:
    assert main(["--mode", "mock"]) == 2


def test_cli_live_not_ready() -> None:
    assert main(["--mode", "live", "--yes"]) == 2
