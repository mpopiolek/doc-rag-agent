from __future__ import annotations

import os
from typing import Any

_client: Any | None = None
_import_failed = False


def _keys_present() -> bool:
    return bool(
        os.environ.get("LANGFUSE_PUBLIC_KEY")
        and os.environ.get("LANGFUSE_SECRET_KEY")
    )


def is_tracing_active() -> bool:
    """True when Langfuse keys are set and the optional package imports."""
    global _client, _import_failed
    if _import_failed or not _keys_present():
        return False
    if _client is not None:
        return True
    try:
        from langfuse import get_client as _get_langfuse_client
    except ImportError:
        try:
            from langfuse import Langfuse as _get_langfuse_client
        except ImportError:
            _import_failed = True
            return False
    _client = _get_langfuse_client()
    return True


def get_client() -> Any | None:
    """Return the Langfuse client when tracing is active, else None."""
    if not is_tracing_active():
        return None
    return _client


def flush() -> None:
    """Flush buffered observations; no-op when tracing is inactive.

    Safe on long-running uvicorn (background export exists); required for
    short-lived scripts and keeps TestClient / local smoke paths reliable.
    """
    client = get_client()
    if client is None:
        return
    client.flush()


def shutdown_tracing() -> None:
    """Shut down the client and clear local state; no-op when inactive."""
    global _client
    if _client is None:
        return
    client = _client
    _client = None
    client.shutdown()
