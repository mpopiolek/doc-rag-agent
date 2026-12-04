"""Offline evaluation harness for cited-answer (FR-010)."""

from ai_portfolio.eval.cases import Case, Expect, load_cases, validate_cases
from ai_portfolio.eval.dataset_sync import DatasetSyncError, sync_cases_to_langfuse
from ai_portfolio.eval.runner import EvalReport, ItemReport, format_report, run_eval
from ai_portfolio.eval.scorers import score_case

__all__ = [
    "Case",
    "DatasetSyncError",
    "EvalReport",
    "Expect",
    "ItemReport",
    "format_report",
    "load_cases",
    "run_eval",
    "score_case",
    "sync_cases_to_langfuse",
    "validate_cases",
]
