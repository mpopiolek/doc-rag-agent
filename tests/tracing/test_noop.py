from __future__ import annotations

from ai_portfolio.tracing import (
    flush,
    is_tracing_active,
    shutdown_tracing,
    with_span,
    with_trace,
)


def test_tracing_inactive_without_keys(monkeypatch) -> None:
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    assert is_tracing_active() is False


def test_noop_helpers_without_keys(monkeypatch) -> None:
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)

    seen = False
    with with_trace(name="ask", input={"question": "q"}, tags=["ask"]) as root:
        assert root is None
        with with_span(name="search", as_type="retriever") as child:
            assert child is None
            seen = True
    assert seen is True

    flush()
    shutdown_tracing()
