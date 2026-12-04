from __future__ import annotations

import logging
from typing import Any

from ai_portfolio.eval.cases import Case
from ai_portfolio.tracing import flush, get_client, is_tracing_active

logger = logging.getLogger(__name__)

DEFAULT_DATASET_NAME = "cited-answer-poc"


class DatasetSyncError(RuntimeError):
    """Raised when Langfuse dataset sync cannot run."""


def sync_cases_to_langfuse(
    cases: list[Case],
    *,
    dataset_name: str = DEFAULT_DATASET_NAME,
) -> int:
    """Upsert local cases into a Langfuse dataset. Returns item count attempted.

    Soft dependency: requires active Langfuse keys + optional ``langfuse`` package.
    Best-effort against SDK shape differences — failures become DatasetSyncError.
    """
    if not is_tracing_active():
        raise DatasetSyncError(
            "Langfuse tracing is inactive (set LANGFUSE_* and uv sync --extra observability)"
        )
    client = get_client()
    if client is None:
        raise DatasetSyncError("Langfuse client is unavailable")

    _ensure_dataset(client, dataset_name)
    synced = 0
    for case in cases:
        expected = {
            "kind": case.expect.kind,
            "require_search": case.expect.require_search,
            "require_grounded": case.expect.require_grounded,
            "must_cite_source": case.expect.must_cite_source,
        }
        _create_item(
            client,
            dataset_name=dataset_name,
            item_id=case.id,
            input_payload={"question": case.question},
            expected_output=expected,
        )
        synced += 1
    flush()
    return synced


def _ensure_dataset(client: Any, name: str) -> None:
    create = getattr(client, "create_dataset", None)
    if not callable(create):
        raise DatasetSyncError("Langfuse client has no create_dataset()")
    try:
        create(name=name)
    except Exception as exc:
        # Dataset may already exist — continue to items.
        logger.info("create_dataset(%s) note: %s", name, exc)


def _create_item(
    client: Any,
    *,
    dataset_name: str,
    item_id: str,
    input_payload: dict[str, Any],
    expected_output: dict[str, Any],
) -> None:
    create_item = getattr(client, "create_dataset_item", None)
    if not callable(create_item):
        raise DatasetSyncError("Langfuse client has no create_dataset_item()")
    try:
        create_item(
            dataset_name=dataset_name,
            id=item_id,
            input=input_payload,
            expected_output=expected_output,
        )
    except TypeError:
        # Older / alternate kw names
        create_item(
            dataset_name=dataset_name,
            input=input_payload,
            expected_output=expected_output,
            metadata={"case_id": item_id},
        )
    except Exception as exc:
        raise DatasetSyncError(f"failed to sync item {item_id}: {exc}") from exc
