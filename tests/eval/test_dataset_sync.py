from __future__ import annotations

import pytest

from ai_portfolio.eval.cases import Case, Expect
from ai_portfolio.eval.dataset_sync import DatasetSyncError, sync_cases_to_langfuse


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
