from __future__ import annotations

import re
from collections.abc import Sequence

from ai_portfolio.retrieval.models import Hit

ADM_FIELD_RE = re.compile(r"ADM(?:\.[A-Z0-9_]+)+")
MENU_PATH_RE = re.compile(r"[^\s]+(?:\s*->\s*[^\s]+)+")


def has_ungrounded_identifiers(prose: str, hits: Sequence[Hit]) -> bool:
    """True when prose names an ADM field or `` -> `` path absent from hit text."""
    cited = "".join(hit.content for hit in hits)
    for field in ADM_FIELD_RE.findall(prose):
        if field not in cited:
            return True
    for raw_path in MENU_PATH_RE.findall(prose):
        path = raw_path.rstrip(".,;:!?")
        if path and path not in cited:
            return True
    return False
