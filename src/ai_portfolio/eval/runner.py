from __future__ import annotations

import os
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from ai_portfolio.cited_answer import MockCompleter, OpenAICompleter, answer_question
from ai_portfolio.cited_answer.completer import Completer
from ai_portfolio.cited_answer.models import AnswerResult
from ai_portfolio.eval.cases import Case
from ai_portfolio.eval.scorers import score_case
from ai_portfolio.retrieval.db import init_db
from ai_portfolio.retrieval.embeddings import Embedder, MockEmbedder, OpenAIEmbedder
from ai_portfolio.retrieval.indexer import index_seed
from ai_portfolio.tracing import (
    begin_call_log,
    clear_call_log,
    flush,
    get_call_log,
    with_trace,
)

DEFAULT_CONCURRENCY = 2
SCORER_NAMES = ("cited_and_hits", "grounding", "search_used")
EvalMode = Literal["mock", "live"]


@dataclass(frozen=True)
class ItemReport:
    case_id: str
    question: str
    result_kind: str
    scores: dict[str, int]
    call_log: tuple[str, ...]
    passed: bool
    error: str | None = None


@dataclass
class EvalReport:
    items: list[ItemReport] = field(default_factory=list)
    mode: str = "mock"

    @property
    def passed(self) -> bool:
        return bool(self.items) and all(item.passed for item in self.items)

    def aggregate_rates(self) -> dict[str, float]:
        if not self.items:
            return {name: 0.0 for name in SCORER_NAMES}
        totals = {name: 0 for name in SCORER_NAMES}
        for item in self.items:
            for name in SCORER_NAMES:
                totals[name] += item.scores.get(name, 0)
        n = len(self.items)
        return {name: totals[name] / n for name in SCORER_NAMES}


def build_mock_index(
    seed_dir: str | Path,
    db_path: str | Path | None = None,
    *,
    force: bool = False,
) -> Path:
    """Index seed with MockEmbedder into db_path (or a temp file).

    When ``db_path`` points at an existing file, refuse to delete it unless
    ``force=True``. Temp paths created by this helper may always be replaced.
    """
    owns_temp = db_path is None
    if db_path is not None:
        path = Path(db_path)
    else:
        fd, name = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if not owns_temp and not force:
            raise ValueError(
                f"refusing to overwrite existing index at {path}; pass force=True"
            )
        path.unlink()
    conn = init_db(path)
    try:
        index_seed(conn, seed_dir, MockEmbedder())
    finally:
        conn.close()
    return path


def _run_one_case(
    case: Case,
    *,
    db_path: Path,
    mode: EvalMode,
    completer: Completer | None,
    embedder: Embedder | None,
) -> ItemReport:
    begin_call_log()
    try:
        if mode == "mock":
            prose = case.mock_prose
            active_completer: Completer = (
                MockCompleter(prose=prose) if prose is not None else MockCompleter()
            )
            active_embedder: Embedder = MockEmbedder()
        else:
            if completer is None or embedder is None:
                raise RuntimeError("live mode requires completer and embedder")
            active_completer = completer
            active_embedder = embedder
        try:
            with with_trace(
                name="eval.case",
                input={"id": case.id, "question": case.question},
                metadata={"mode": mode},
                tags=["eval", mode],
            ):
                result = answer_question(
                    case.question,
                    completer=active_completer,
                    embedder=active_embedder,
                    db_path=db_path,
                )
        except Exception as exc:  # noqa: BLE001 — surface per-case failure in report
            return ItemReport(
                case_id=case.id,
                question=case.question,
                result_kind="error",
                scores={name: 0 for name in SCORER_NAMES},
                call_log=tuple(get_call_log()),
                passed=False,
                error=str(exc),
            )
        call_log = tuple(get_call_log())
        scores = score_case(result, case.expect, call_log)
        passed = all(scores[name] == 1 for name in SCORER_NAMES)
        return ItemReport(
            case_id=case.id,
            question=case.question,
            result_kind=result.kind,
            scores=scores,
            call_log=call_log,
            passed=passed,
        )
    finally:
        clear_call_log()


def run_eval(
    cases: list[Case],
    *,
    db_path: Path,
    concurrency: int = DEFAULT_CONCURRENCY,
    mode: EvalMode = "mock",
    completer: Completer | None = None,
    embedder: Embedder | None = None,
) -> EvalReport:
    """Run cases concurrently; CallLog is owned inside each worker."""
    if mode not in ("mock", "live"):
        raise ValueError(f"unsupported mode: {mode!r}")
    if concurrency < 1:
        raise ValueError("concurrency must be >= 1")
    if mode == "live":
        active_completer = completer or OpenAICompleter()
        active_embedder = embedder or OpenAIEmbedder()
    else:
        active_completer = completer
        active_embedder = embedder

    report = EvalReport(mode=mode)
    workers = min(concurrency, len(cases)) or 1
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {
                pool.submit(
                    _run_one_case,
                    case,
                    db_path=db_path,
                    mode=mode,
                    completer=active_completer,
                    embedder=active_embedder,
                ): case.id
                for case in cases
            }
            by_id: dict[str, ItemReport] = {}
            for future in as_completed(futures):
                item = future.result()
                by_id[item.case_id] = item
        report.items = [by_id[case.id] for case in cases]
    finally:
        flush()
    return report


def format_report(report: EvalReport) -> str:
    lines: list[str] = [f"Offline eval ({report.mode})", ""]
    for item in report.items:
        status = "PASS" if item.passed else "FAIL"
        lines.append(f"{item.case_id}  {status}  kind={item.result_kind}")
        if item.error:
            lines.append(f"  error: {item.error}")
        lines.append(
            "  cite={cited_and_hits}  grounding={grounding}  search-used={search_used}".format(
                **item.scores
            )
        )
        lines.append(f"  call_log={list(item.call_log)}")
    rates = report.aggregate_rates()
    n = len(report.items)
    passed_n = sum(1 for item in report.items if item.passed)
    lines.append("")
    lines.append(
        f"Aggregate: {passed_n}/{n} cases  "
        f"cite={rates['cited_and_hits']:.0%}  "
        f"grounding={rates['grounding']:.0%}  "
        f"search-used={rates['search_used']:.0%}"
    )
    lines.append("Verdict: " + ("PASS" if report.passed else "FAIL"))
    return "\n".join(lines)


__all__ = [
    "AnswerResult",
    "DEFAULT_CONCURRENCY",
    "EvalMode",
    "EvalReport",
    "ItemReport",
    "SCORER_NAMES",
    "build_mock_index",
    "format_report",
    "run_eval",
]
