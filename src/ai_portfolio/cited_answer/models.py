from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ai_portfolio.retrieval.models import Hit

AnswerKind = Literal["cited", "empty", "index_unavailable"]


@dataclass(frozen=True)
class AnswerResult:
    kind: AnswerKind
    prose: str = ""
    hits: tuple[Hit, ...] = ()
