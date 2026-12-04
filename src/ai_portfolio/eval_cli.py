from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from ai_portfolio.eval.cases import DatasetError, load_cases
from ai_portfolio.eval.runner import (
    DEFAULT_CONCURRENCY,
    build_mock_index,
    format_report,
    run_eval,
)
from ai_portfolio.retrieval.db import DEFAULT_DB_PATH

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = PROJECT_ROOT / "evals" / "cited-answer.cases.json"
DEFAULT_SEED_DIR = PROJECT_ROOT / "data" / "seed"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline eval for cited-answer (FR-010). Mock-first; live in a later phase.",
    )
    parser.add_argument(
        "--dataset",
        default=os.environ.get("AI_PORTFOLIO_EVAL_DATASET", str(DEFAULT_DATASET)),
        help="Path to JSON cases (default: evals/cited-answer.cases.json)",
    )
    parser.add_argument(
        "--mode",
        choices=("mock", "live"),
        default="mock",
        help="mock = local MockCompleter/MockEmbedder (default); live = real API (phase 4)",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=DEFAULT_CONCURRENCY,
        help=f"Worker threads (default: {DEFAULT_CONCURRENCY})",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip interactive confirms (required for non-interactive mock/CI)",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="Existing SQLite index path (default: build a temp mock index from --seed-dir)",
    )
    parser.add_argument(
        "--seed-dir",
        default=os.environ.get("AI_PORTFOLIO_SEED_DIR", str(DEFAULT_SEED_DIR)),
        help="Seed .md directory used when building a mock index",
    )
    args = parser.parse_args(argv)

    if args.mode == "live":
        print(
            "live mode is not wired in this phase; use --mode mock (phase 4 adds live).",
            file=sys.stderr,
        )
        return 2

    if not args.yes:
        print(
            "Refusing to run without --yes (protects against accidental live spend later).",
            file=sys.stderr,
        )
        return 2

    try:
        cases = load_cases(args.dataset)
    except DatasetError as exc:
        print(f"dataset error: {exc}", file=sys.stderr)
        return 2

    owns_temp = args.db is None
    if owns_temp:
        db_path = build_mock_index(args.seed_dir)
    else:
        db_path = Path(args.db)
        if not db_path.is_file():
            # Allow explicit default path hint when user meant the project index.
            fallback = Path(os.environ.get("AI_PORTFOLIO_DB", str(DEFAULT_DB_PATH)))
            print(f"database not found: {db_path} (tried; default would be {fallback})", file=sys.stderr)
            return 2

    try:
        report = run_eval(
            cases,
            db_path=db_path,
            concurrency=args.concurrency,
            mode=args.mode,
        )
    finally:
        if owns_temp:
            try:
                db_path.unlink(missing_ok=True)
            except OSError:
                pass

    print(format_report(report))
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
