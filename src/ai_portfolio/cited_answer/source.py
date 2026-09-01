from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ai_portfolio.retrieval.models import SeedReadError
from ai_portfolio.retrieval.search import read_document


class SourceOverlayError(Exception):
    """Public overlay failure: HTTP status plus a message with no disk path."""

    def __init__(self, status_code: int, public_message: str) -> None:
        super().__init__(public_message)
        self.status_code = status_code
        self.public_message = public_message


@dataclass(frozen=True)
class SourceOverlay:
    source: str
    document: str
    start_char: int
    end_char: int

    @property
    def marked(self) -> str:
        return self.document[self.start_char : self.end_char]

    @property
    def before(self) -> str:
        return self.document[: self.start_char]

    @property
    def after(self) -> str:
        return self.document[self.end_char :]


def load_source_overlay(
    source: str,
    start_char: int,
    end_char: int,
    *,
    seed_dir: str | Path | None = None,
) -> SourceOverlay:
    try:
        document = read_document(source, seed_dir=seed_dir)
    except SeedReadError:
        raise SourceOverlayError(404, "Nie znaleziono źródła") from None
    if start_char < 0 or end_char < start_char or end_char > len(document):
        raise SourceOverlayError(400, "Nieprawidłowy zakres")
    return SourceOverlay(
        source=source,
        document=document,
        start_char=start_char,
        end_char=end_char,
    )
