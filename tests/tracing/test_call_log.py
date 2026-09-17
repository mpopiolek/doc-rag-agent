from __future__ import annotations

from ai_portfolio.tracing import (
    begin_call_log,
    clear_call_log,
    get_call_log,
    with_span,
)


def test_call_log_works_when_langfuse_inactive(monkeypatch) -> None:
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    begin_call_log()
    try:
        with with_span(name="search", as_type="retriever"):
            pass
        assert get_call_log() == ["search"]
    finally:
        clear_call_log()


def test_call_log_silent_without_begin() -> None:
    clear_call_log()
    with with_span(name="search"):
        pass
    assert get_call_log() == []
