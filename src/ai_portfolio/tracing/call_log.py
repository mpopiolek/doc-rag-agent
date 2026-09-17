from __future__ import annotations

from contextvars import ContextVar

_call_log: ContextVar[list[str] | None] = ContextVar("ai_portfolio_call_log", default=None)


def begin_call_log() -> list[str]:
    """Start a fresh CallLog for the current request / eval case."""
    log: list[str] = []
    _call_log.set(log)
    return log


def clear_call_log() -> None:
    """Drop the CallLog for this context (e.g. after a case finishes)."""
    _call_log.set(None)


def get_call_log() -> list[str]:
    """Return a copy of span names recorded in this context, or []."""
    log = _call_log.get()
    return list(log) if log is not None else []


def record_span(name: str) -> None:
    """Append a span name when a CallLog is active; no-op otherwise."""
    log = _call_log.get()
    if log is not None:
        log.append(name)
