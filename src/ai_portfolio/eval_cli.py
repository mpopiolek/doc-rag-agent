from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from ai_portfolio.eval.cases import DatasetError, cases_for_mode, load_cases
from ai_portfolio.eval.dataset_sync import DatasetSyncError, sync_cases_to_langfuse
from ai_portfolio.eval.runner import (
    DEFAULT_CONCURRENCY,
    build_mock_index,
    format_report,
    run_eval,
)
from ai_portfolio.openai_compat import llm_api_key
from ai_portfolio.retrieval.db import DEFAULT_DB_PATH

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = PROJECT_ROOT / "evals" / "cited-answer.cases.json"
DEFAULT_SEED_DIR = PROJECT_ROOT / "data" / "seed"


def _confirm_live(n_cases: int) -> bool:
    prompt = (
        f"Run {n_cases} live eval case(s) with OpenAICompleter/OpenAIEmbedder "
        "(paid API calls). Continue? [y/N] "
    )
    try:
        answer = input(prompt)
    except EOFError:
        return False
    return answer.strip().lower() in {"y", "yes"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline eval for cited-answer (FR-010). Mock-first; optional live + Langfuse sync.",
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
        help="mock = MockCompleter/MockEmbedder (default); live = real Completer/Embedder",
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
        help="Skip interactive confirms (required for non-interactive live / CI)",
    )
    parser.add_argument(
        "--db",
        default=None,
        help=(
            "SQLite index path. Mock default: build a temp mock index from --seed-dir. "
            "Live default: AI_PORTFOLIO_DB or .data/retrieval.db (must be real-embedder index)."
        ),
    )
    parser.add_argument(
        "--seed-dir",
        default=os.environ.get("AI_PORTFOLIO_SEED_DIR", str(DEFAULT_SEED_DIR)),
        help="Seed .md directory used when building a mock index",
    )
    parser.add_argument(
        "--sync-langfuse",
        action="store_true",
        help="After the run, upsert cases into a Langfuse dataset (optional; needs LANGFUSE_*)",
    )
    args = parser.parse_args(argv)

    try:
        cases = load_cases(args.dataset)
    except DatasetError as exc:
        print(f"dataset error: {exc}", file=sys.stderr)
        return 2

    cases = cases_for_mode(cases, args.mode)
    if not cases:
        print("no cases left after mode filter", file=sys.stderr)
        return 2

    if args.mode == "live":
        if not llm_api_key():
            print(
                "live mode needs OPENROUTER_API_KEY (or OPENAI_API_KEY when not on OpenRouter). "
                "Set it in this shell, then re-index without --mock-embedder.",
                file=sys.stderr,
            )
            return 2
        if not args.yes:
            if not sys.stdin.isatty():
                print(
                    "live mode needs a TTY confirm or --yes (refusing non-interactive spend).",
                    file=sys.stderr,
                )
                return 2
            if not _confirm_live(len(cases)):
                print("aborted.", file=sys.stderr)
                return 2

    owns_temp = False
    if args.mode == "mock":
        if args.db is None:
            owns_temp = True
            db_path = build_mock_index(args.seed_dir)
        else:
            db_path = Path(args.db)
            if not db_path.is_file():
                print(f"database not found: {db_path}", file=sys.stderr)
                return 2
    else:
        raw_db = args.db or os.environ.get("AI_PORTFOLIO_DB", str(DEFAULT_DB_PATH))
        db_path = Path(raw_db)
        if not db_path.is_file():
            print(
                f"live mode needs an existing index at {db_path} "
                "(run: uv run python -m ai_portfolio.index  without --mock-embedder).",
                file=sys.stderr,
            )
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

    if args.sync_langfuse:
        try:
            n = sync_cases_to_langfuse(cases)
            print(f"Langfuse dataset sync: {n} item(s)")
        except DatasetSyncError as exc:
            print(f"Langfuse dataset sync failed: {exc}", file=sys.stderr)
            return 1

    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
