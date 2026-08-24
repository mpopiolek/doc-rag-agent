from __future__ import annotations

from dataclasses import dataclass


class IndexNotReadyError(Exception):
    """Raised when the retrieval database is missing or has no indexed documents."""


class SeedReadError(Exception):
    """Raised when a seed file cannot be read for the requested source name."""


@dataclass(frozen=True)
class Hit:
    source: str
    start_char: int
    end_char: int
    content: str
    section: str | None = None
