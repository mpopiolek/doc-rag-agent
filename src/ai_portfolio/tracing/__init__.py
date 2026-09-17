"""Thin Langfuse wrapper: soft-import, no-op without keys or the optional package."""

from ai_portfolio.tracing.call_log import (
    begin_call_log,
    clear_call_log,
    get_call_log,
    record_span,
)
from ai_portfolio.tracing.init import (
    flush,
    get_client,
    is_tracing_active,
    shutdown_tracing,
)
from ai_portfolio.tracing.spans import with_span, with_trace

__all__ = [
    "begin_call_log",
    "clear_call_log",
    "flush",
    "get_call_log",
    "get_client",
    "is_tracing_active",
    "record_span",
    "shutdown_tracing",
    "with_span",
    "with_trace",
]
