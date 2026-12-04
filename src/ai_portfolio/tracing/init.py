from __future__ import annotations

import logging
import os
import threading
from typing import Any

logger = logging.getLogger(__name__)

_client: Any | None = None
_import_failed = False
_client_lock = threading.Lock()


def _env_value(name: str) -> str:
    raw = os.environ.get(name, "").strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1].strip()
    return raw


def _keys_present() -> bool:
    return bool(_env_value("LANGFUSE_PUBLIC_KEY") and _env_value("LANGFUSE_SECRET_KEY"))


def is_tracing_active() -> bool:
    """True when Langfuse keys are set and the optional package imports."""
    global _client, _import_failed
    if not _keys_present():
        return False
    with _client_lock:
        if _import_failed:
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
        try:
            _client = _get_langfuse_client()
        except Exception:
            # Transient SDK/network failures: soft-fail this call, allow retry later.
            logger.exception("Langfuse client init failed; tracing disabled for now")
            _client = None
            return False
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
    try:
        client.flush()
    except Exception:
        logger.exception("Langfuse flush failed")


def shutdown_tracing() -> None:
    """Shut down the client and clear local state; no-op when inactive."""
    global _client
    with _client_lock:
        if _client is None:
            return
        client = _client
        _client = None
    try:
        client.shutdown()
    except Exception:
        logger.exception("Langfuse shutdown failed")
