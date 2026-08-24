from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from ai_portfolio.retrieval.db import init_db
from ai_portfolio.retrieval.embeddings import MockEmbedder
from ai_portfolio.retrieval.indexer import index_seed

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _write_seed(directory: Path, name: str, text: str) -> Path:
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return path


def test_reindex_same_hash_does_not_duplicate_documents(tmp_path: Path) -> None:
    seed_dir = tmp_path / "seed"
    seed_dir.mkdir()
    _write_seed(seed_dir, "proc.md", "Procedura testowa statusu skierowania w HIS.\n")
    db_path = tmp_path / "retrieval.db"
    embedder = MockEmbedder()

    conn = init_db(db_path)
    try:
        index_seed(conn, seed_dir, embedder)
        index_seed(conn, seed_dir, embedder)
        count = conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()["n"]
        assert count == 1
    finally:
        conn.close()


def test_content_change_replaces_chunks_and_vectors(tmp_path: Path) -> None:
    seed_dir = tmp_path / "seed"
    seed_dir.mkdir()
    seed_file = _write_seed(seed_dir, "proc.md", "Pierwsza wersja procedury przyjęcia.\n")
    db_path = tmp_path / "retrieval.db"
    embedder = MockEmbedder()

    conn = init_db(db_path)
    try:
        index_seed(conn, seed_dir, embedder)
        old_chunk_ids = {row["chunk_id"] for row in conn.execute("SELECT chunk_id FROM chunks_vec")}
        old_hash = conn.execute("SELECT hash FROM documents WHERE source = ?", ("proc.md",)).fetchone()["hash"]
        assert old_chunk_ids

        seed_file.write_text("Druga wersja procedury przyjęcia, inna tresc.\n", encoding="utf-8")
        index_seed(conn, seed_dir, embedder)

        new_hash = conn.execute("SELECT hash FROM documents WHERE source = ?", ("proc.md",)).fetchone()["hash"]
        new_chunk_ids = {row["chunk_id"] for row in conn.execute("SELECT chunk_id FROM chunks_vec")}
        leftover = conn.execute(
            "SELECT chunk_id FROM chunks_vec WHERE chunk_id IN ({})".format(
                ",".join("?" for _ in old_chunk_ids)
            ),
            tuple(old_chunk_ids),
        ).fetchall()

        assert new_hash != old_hash
        assert leftover == []
        assert new_chunk_ids
        assert old_chunk_ids.isdisjoint(new_chunk_ids)
    finally:
        conn.close()


def test_missing_seed_dir_raises_without_pruning(tmp_path: Path) -> None:
    seed_dir = tmp_path / "seed"
    seed_dir.mkdir()
    _write_seed(seed_dir, "proc.md", "Procedura testowa statusu skierowania w HIS.\n")
    db_path = tmp_path / "retrieval.db"
    embedder = MockEmbedder()

    conn = init_db(db_path)
    try:
        index_seed(conn, seed_dir, embedder)
        assert conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()["n"] == 1

        missing = tmp_path / "does-not-exist"
        with pytest.raises(FileNotFoundError, match="does not exist"):
            index_seed(conn, missing, embedder)

        assert conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()["n"] == 1
        assert not missing.exists()
    finally:
        conn.close()


def test_empty_existing_seed_dir_prunes_documents(tmp_path: Path) -> None:
    seed_dir = tmp_path / "seed"
    seed_dir.mkdir()
    _write_seed(seed_dir, "proc.md", "Procedura testowa statusu skierowania w HIS.\n")
    db_path = tmp_path / "retrieval.db"
    embedder = MockEmbedder()

    conn = init_db(db_path)
    try:
        index_seed(conn, seed_dir, embedder)
        (seed_dir / "proc.md").unlink()
        index_seed(conn, seed_dir, embedder)
        assert conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()["n"] == 0
    finally:
        conn.close()


def test_index_cli_exits_zero_with_mock_embedder(tmp_path: Path) -> None:
    db_path = tmp_path / "retrieval.db"
    seed_dir = PROJECT_ROOT / "data" / "seed"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ai_portfolio.index",
            "--mock-embedder",
            "--db",
            str(db_path),
            "--seed-dir",
            str(seed_dir),
        ],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert db_path.is_file()
