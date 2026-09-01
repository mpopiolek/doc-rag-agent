from __future__ import annotations

from pathlib import Path

import pytest

from ai_portfolio.retrieval.db import init_db
from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.retrieval.indexer import index_seed
from ai_portfolio.retrieval.models import IndexNotReadyError, SeedReadError
from ai_portfolio.retrieval.search import read, read_document, search

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SEED_DIR = PROJECT_ROOT / "data" / "seed"
GOLDEN_SOURCE = "procedura-status-skierowania.md"
FIELD_ANCHOR = "ADM.PRZYJECIE.SKIER_STATUS"
FTS_TOKEN = "FTSUNIQTOKEN42"


class BoomEmbedder:
    def embed(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError("embedding unavailable")


def test_missing_db_file_raises_index_not_ready(tmp_path: Path) -> None:
    missing = tmp_path / "no-such.db"
    with pytest.raises(IndexNotReadyError):
        search("status skierowania", db_path=missing, embedder=MockEmbedder())


def test_empty_documents_table_raises_index_not_ready(tmp_path: Path) -> None:
    db_path = tmp_path / "empty.db"
    conn = init_db(db_path)
    conn.close()
    with pytest.raises(IndexNotReadyError):
        search("status skierowania", db_path=db_path, embedder=MockEmbedder())


def test_indexed_nonsense_query_returns_empty_list(tmp_path: Path) -> None:
    seed_dir = tmp_path / "seed"
    seed_dir.mkdir()
    (seed_dir / "proc.md").write_text("Procedura przyjęcia bez rzadkiego tokenu.\n", encoding="utf-8")
    db_path = tmp_path / "retrieval.db"
    conn = init_db(db_path)
    try:
        index_seed(conn, seed_dir, MockEmbedder())
    finally:
        conn.close()

    hits = search(
        "zzzznonexistenttokenxyz",
        db_path=db_path,
        embedder=BoomEmbedder(),
    )
    assert hits == []


def test_embedder_failure_falls_back_to_fts(tmp_path: Path) -> None:
    seed_dir = tmp_path / "seed"
    seed_dir.mkdir()
    (seed_dir / "proc.md").write_text(
        f"Unikalny znacznik {FTS_TOKEN} tylko w tej procedurze.\n",
        encoding="utf-8",
    )
    db_path = tmp_path / "retrieval.db"
    conn = init_db(db_path)
    try:
        index_seed(conn, seed_dir, MockEmbedder())
    finally:
        conn.close()

    hits = search(FTS_TOKEN, db_path=db_path, embedder=BoomEmbedder())
    assert hits
    assert all(FTS_TOKEN in hit.content for hit in hits)


def test_read_golden_range_matches_file_and_bad_basename_errors() -> None:
    text = (SEED_DIR / GOLDEN_SOURCE).read_text(encoding="utf-8")
    start = text.index(FIELD_ANCHOR)
    end = start + len(FIELD_ANCHOR)
    document = read_document(GOLDEN_SOURCE, seed_dir=SEED_DIR)
    assert document == text
    assert document[start:end] == read(GOLDEN_SOURCE, start, end, seed_dir=SEED_DIR)

    with pytest.raises(SeedReadError):
        read("nie-ma-takiego-pliku.md", 0, 10, seed_dir=SEED_DIR)
    with pytest.raises(SeedReadError):
        read("../pyproject.toml", 0, 10, seed_dir=SEED_DIR)
    with pytest.raises(SeedReadError, match="Invalid character range"):
        read(GOLDEN_SOURCE, -1, 10, seed_dir=SEED_DIR)
    with pytest.raises(SeedReadError, match="Invalid seed source"):
        read_document("../pyproject.toml", seed_dir=SEED_DIR)
    with pytest.raises(SeedReadError, match="Seed file not found"):
        read_document("nie-ma-takiego-pliku.md", seed_dir=SEED_DIR)


def test_read_undecodable_file_raises_seed_read_error(tmp_path: Path) -> None:
    seed_dir = tmp_path / "seed"
    seed_dir.mkdir()
    (seed_dir / "broken.md").write_bytes(b"\xff\xfe not utf-8")
    with pytest.raises(SeedReadError, match="cannot be read"):
        read("broken.md", 0, 4, seed_dir=seed_dir)
