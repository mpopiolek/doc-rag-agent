from __future__ import annotations

import pytest

from ai_portfolio.eval.cases import Case, Expect
from ai_portfolio.eval.dataset_sync import (
    DatasetSyncError,
    _create_item,
    _ensure_dataset,
    sync_cases_to_langfuse,
)


def test_sync_requires_active_langfuse(monkeypatch) -> None:
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    cases = [
        Case(
            id="c1",
            question="hello world",
            expect=Expect(kind="empty", require_search=False),
        )
    ]
    with pytest.raises(DatasetSyncError, match="inactive"):
        sync_cases_to_langfuse(cases)


def test_ensure_dataset_reraises_non_exists_errors() -> None:
    class Client:
        def create_dataset(self, name: str) -> None:
            raise RuntimeError("401 unauthorized")

    with pytest.raises(DatasetSyncError, match="failed to create dataset"):
        _ensure_dataset(Client(), "cited-answer-poc")


def test_ensure_dataset_ignores_already_exists() -> None:
    class Client:
        def create_dataset(self, name: str) -> None:
            raise RuntimeError("Dataset already exists")

    _ensure_dataset(Client(), "cited-answer-poc")


def test_create_item_fallback_failure_is_dataset_sync_error() -> None:
    class Client:
        def create_dataset_item(self, **kwargs):  # noqa: ANN003
            if "id" in kwargs:
                raise TypeError("unexpected keyword argument 'id'")
            raise RuntimeError("network down")

    with pytest.raises(DatasetSyncError, match="failed to sync item c1"):
        _create_item(
            Client(),
            dataset_name="cited-answer-poc",
            item_id="c1",
            input_payload={"question": "q"},
            expected_output={"kind": "empty"},
        )
