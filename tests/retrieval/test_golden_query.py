from __future__ import annotations

from pathlib import Path

from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.retrieval.search import read, search

FIELD_ANCHOR = "ADM.PRZYJECIE.SKIER_STATUS"
GOLDEN_SOURCE = "procedura-status-skierowania.md"
PRD_QUESTION = "Gdzie w systemie ustawiam status skierowania po przyjęciu pacjenta?"
SEED_DIR = Path(__file__).resolve().parents[2] / "data" / "seed"


def _golden_paragraph_span(text: str) -> tuple[int, int]:
    anchor_at = text.index(FIELD_ANCHOR)
    para_start = text.rfind("\n\n", 0, anchor_at)
    start = 0 if para_start == -1 else para_start + 2
    para_end = text.find("\n\n", anchor_at)
    end = len(text) if para_end == -1 else para_end
    return start, end


def _ranges_overlap(left_start: int, left_end: int, right_start: int, right_end: int) -> bool:
    return left_start < right_end and right_start < left_end


def test_prd_question_hit_overlaps_golden_paragraph_and_read_contains_anchor(
    indexed_db_path: Path,
) -> None:
    source_text = (SEED_DIR / GOLDEN_SOURCE).read_text(encoding="utf-8")
    gold_start, gold_end = _golden_paragraph_span(source_text)
    assert FIELD_ANCHOR in source_text[gold_start:gold_end]

    hits = search(PRD_QUESTION, db_path=indexed_db_path, embedder=MockEmbedder())
    matching = [
        hit
        for hit in hits
        if hit.source == GOLDEN_SOURCE
        and _ranges_overlap(hit.start_char, hit.end_char, gold_start, gold_end)
    ]
    assert matching, "PRD question must return a hit overlapping the golden referral-status paragraph"

    hit = matching[0]
    assert hit.content == source_text[hit.start_char : hit.end_char]
    excerpt = read(hit.source, hit.start_char, hit.end_char, seed_dir=SEED_DIR)
    assert FIELD_ANCHOR in excerpt
