from __future__ import annotations

from typing import Literal

ActionKind = Literal["note", "flag"]
ActionStatus = Literal["waiting", "approved"]
Citation = tuple[str, int, int]


class HitlError(Exception):
    """Domain error for HITL request, approve, or reject."""


class HitlValidationError(HitlError):
    """Raised when a note has no body or kind is invalid."""


class HitlPendingNotFound(HitlError):
    """Raised when approve or reject targets a missing waiting row."""
