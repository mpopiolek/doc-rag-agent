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


def test_build_mock_index_refuses_overwrite_without_force(tmp_path: Path) -> None:
    target = tmp_path / "retrieval.db"
    build_mock_index(SEED_DIR, target)
    try:
        build_mock_index(SEED_DIR, target)
        raise AssertionError("expected ValueError on overwrite")
    except ValueError as exc:
        assert "force=True" in str(exc)
    build_mock_index(SEED_DIR, target, force=True)
    assert target.is_file()


def test_cli_mock_yes_exits_zero() -> None:
    assert main(["--mode", "mock", "--yes"]) == 0


def test_cli_mock_without_yes_still_runs() -> None:
    assert main(["--mode", "mock"]) == 0


def test_cli_live_without_api_key_exits_2(monkeypatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert main(["--mode", "live", "--yes"]) == 2


def test_cli_live_without_index_exits_2(tmp_path: Path, monkeypatch) -> None:
    missing = tmp_path / "no-such.db"
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test-not-used")
    monkeypatch.delenv("AI_PORTFOLIO_DB", raising=False)
    assert main(["--mode", "live", "--yes", "--db", str(missing)]) == 2
