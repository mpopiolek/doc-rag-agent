from __future__ import annotations

from typing import Any

from ai_portfolio.tracing import (
    flush,
    is_tracing_active,
    shutdown_tracing,
    with_span,
    with_trace,
)
import ai_portfolio.tracing.init as init_mod


def test_tracing_inactive_without_keys(monkeypatch) -> None:
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    assert is_tracing_active() is False


def test_whitespace_only_keys_are_inactive(monkeypatch) -> None:
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "   ")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "\t")
    init_mod._client = None
    init_mod._import_failed = False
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


def test_client_init_failure_soft_fails_without_sticky(monkeypatch) -> None:
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-test")
    init_mod._client = None
    init_mod._import_failed = False

    calls = {"n": 0}

    def boom() -> Any:
        calls["n"] += 1
        raise RuntimeError("langfuse init boom")

    import sys
    import types

    fake = types.ModuleType("langfuse")
    fake.get_client = boom  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "langfuse", fake)

    assert init_mod.is_tracing_active() is False
    assert init_mod._import_failed is False
    assert init_mod.is_tracing_active() is False  # retry allowed
    assert calls["n"] == 2


def test_trace_start_failure_yields_none(monkeypatch) -> None:
    class BoomClient:
        def start_as_current_observation(self, **kwargs: Any) -> Any:
            raise RuntimeError("observation boom")

    monkeypatch.setattr(
        "ai_portfolio.tracing.spans.is_tracing_active", lambda: True
    )
    monkeypatch.setattr(
        "ai_portfolio.tracing.spans.get_client", lambda: BoomClient()
    )

    seen = False
    with with_trace(name="ask", input={"question": "q"}) as root:
        assert root is None
        seen = True
    assert seen is True
