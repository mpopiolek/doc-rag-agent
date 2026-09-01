from __future__ import annotations

import re
import sqlite3
import struct
from pathlib import Path

from ai_portfolio.retrieval.db import DEFAULT_DB_PATH, EMBEDDING_DIM, connect_ready_db, require_ready
from ai_portfolio.retrieval.embeddings import Embedder, OpenAIEmbedder
from ai_portfolio.retrieval.models import Hit, SeedReadError

RRF_K = 60
DEFAULT_SEED_DIR = Path(__file__).resolve().parents[3] / "data" / "seed"


def _to_vec_bytes(values: list[float]) -> bytes:
    if len(values) != EMBEDDING_DIM:
        raise ValueError(f"Expected embedding dim {EMBEDDING_DIM}, got {len(values)}")
    return struct.pack(f"{len(values)}f", *values)


def _to_fts_query(query: str) -> str | None:
    cleaned = re.sub(r"[^\w\s]", " ", query, flags=re.UNICODE)
    terms = [term for term in cleaned.split() if len(term) > 1]
    if not terms:
        return None
    return " OR ".join(f'"{term}"' for term in terms)


def search_fts(conn: sqlite3.Connection, query: str, limit: int = 10) -> list[sqlite3.Row]:
    fts_query = _to_fts_query(query)
    if not fts_query:
        return []

    try:
        return conn.execute(
            """SELECT c.id, c.content, c.section, c.start_char, c.end_char, d.source
               FROM chunks_fts
               JOIN chunks c ON c.id = chunks_fts.rowid
               JOIN documents d ON d.id = c.document_id
               WHERE chunks_fts MATCH ?
               ORDER BY rank
               LIMIT ?""",
            (fts_query, limit),
        ).fetchall()
    except sqlite3.Error:
        return []


def search_vector(
    conn: sqlite3.Connection,
    query_embedding: list[float],
    limit: int = 10,
) -> list[sqlite3.Row]:
    rows = conn.execute(
        """SELECT chunk_id, distance
           FROM chunks_vec
           WHERE embedding MATCH ?
           ORDER BY distance
           LIMIT ?""",
        (_to_vec_bytes(query_embedding), limit),
    ).fetchall()
    if not rows:
        return []

    ids = [row["chunk_id"] for row in rows]
    placeholders = ",".join("?" * len(ids))
    chunks = conn.execute(
        f"""SELECT c.id, c.content, c.section, c.start_char, c.end_char, d.source
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.id IN ({placeholders})""",
        ids,
    ).fetchall()
    chunk_map = {row["id"]: row for row in chunks}
    return [chunk_map[row["chunk_id"]] for row in rows if row["chunk_id"] in chunk_map]


def _as_hit(row: sqlite3.Row) -> Hit:
    return Hit(
        source=row["source"],
        start_char=int(row["start_char"]),
        end_char=int(row["end_char"]),
        content=row["content"],
        section=row["section"],
    )


def search(
    query: str,
    *,
    limit: int = 5,
    db_path: str | Path | None = None,
    embedder: Embedder | None = None,
    conn: sqlite3.Connection | None = None,
) -> list[Hit]:
    """Hybrid FTS + vector search. Missing hits are ``[]``; a missing index errors."""
    owns_conn = conn is None
    if owns_conn:
        conn = connect_ready_db(db_path or DEFAULT_DB_PATH)
    else:
        require_ready(conn)

    try:
        fts_limit = limit * 3
        fts_results = search_fts(conn, query, fts_limit)
        vec_results: list[sqlite3.Row] = []
        active_embedder = embedder if embedder is not None else OpenAIEmbedder()
        try:
            query_embedding = active_embedder.embed([query])[0]
            vec_results = search_vector(conn, query_embedding, fts_limit)
        except Exception:
            vec_results = []

        scores: dict[int, dict] = {}
        for rank, row in enumerate(fts_results):
            chunk_id = int(row["id"])
            entry = scores.setdefault(chunk_id, {"row": row, "rrf": 0.0})
            entry["rrf"] += 1.0 / (RRF_K + rank + 1)
        for rank, row in enumerate(vec_results):
            chunk_id = int(row["id"])
            entry = scores.setdefault(chunk_id, {"row": row, "rrf": 0.0})
            entry["rrf"] += 1.0 / (RRF_K + rank + 1)

        ranked = sorted(scores.values(), key=lambda item: item["rrf"], reverse=True)[:limit]
        return [_as_hit(item["row"]) for item in ranked]
    finally:
        if owns_conn:
            conn.close()


def read_document(source: str, *, seed_dir: str | Path | None = None) -> str:
    """Return the full UTF-8 seed file. Source must be a basename (no path traversal)."""
    if Path(source).name != source or not source:
        raise SeedReadError(f"Invalid seed source: {source}")

    directory = Path(seed_dir) if seed_dir is not None else DEFAULT_SEED_DIR
    path = directory / source
    if not path.is_file():
        raise SeedReadError(f"Seed file not found: {source}")

    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SeedReadError(f"Seed file cannot be read: {source}") from exc


def read(
    source: str,
    start_char: int,
    end_char: int,
    *,
    seed_dir: str | Path | None = None,
) -> str:
    """Return ``seed_dir/source[start_char:end_char]``. Source must be a basename."""
    if start_char < 0 or end_char < start_char:
        raise SeedReadError(
            f"Invalid character range: start_char={start_char}, end_char={end_char}"
        )
    text = read_document(source, seed_dir=seed_dir)
    return text[start_char:end_char]
