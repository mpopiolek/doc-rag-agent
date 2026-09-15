"""Thin Langfuse wrapper: soft-import, no-op without keys or the optional package."""

from ai_portfolio.tracing.init import (
    flush,
    get_client,
    is_tracing_active,
    shutdown_tracing,
)
from ai_portfolio.tracing.spans import with_span, with_trace

__all__ = [
    "flush",
    "get_client",
    "is_tracing_active",
    "shutdown_tracing",
    "with_span",
    "with_trace",
]
