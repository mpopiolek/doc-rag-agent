from __future__ import annotations

import hashlib
import struct
import sqlite3
from pathlib import Path

from ai_portfolio.retrieval.chunking import chunk_document
from ai_portfolio.retrieval.db import EMBEDDING_DIM
from ai_portfolio.retrieval.embeddings import Embedder

BATCH_SIZE = 20
SUPPORTED_EXTENSIONS = {".md"}


def _hash_content(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _to_vec_bytes(values: list[float]) -> bytes:
    if len(values) != EMBEDDING_DIM:
        raise ValueError(f"Expected embedding dim {EMBEDDING_DIM}, got {len(values)}")
    return struct.pack(f"{len(values)}f", *values)


def _remove_document(conn: sqlite3.Connection, doc_id: int) -> None:
    conn.execute(
        "DELETE FROM chunks_vec WHERE chunk_id IN "
        "(SELECT id FROM chunks WHERE document_id = ?)",
        (doc_id,),
    )
    conn.execute("DELETE FROM chunks WHERE document_id = ?", (doc_id,))
    conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    conn.commit()


def _index_file(
    conn: sqlite3.Connection,
    file_path: Path,
    source: str,
    embedder: Embedder,
) -> None:
    content = file_path.read_text(encoding="utf-8")
    if not content.strip():
        return

    new_hash = _hash_content(content)
    existing = conn.execute(
        "SELECT id, hash FROM documents WHERE source = ?",
        (source,),
    ).fetchone()

    if existing and existing["hash"] == new_hash:
        return

    if existing:
        _remove_document(conn, existing["id"])

    chunks = chunk_document(content, source=source)
    cursor = conn.execute(
        "INSERT INTO documents (source, content, hash) VALUES (?, ?, ?)",
        (source, content, new_hash),
    )
    doc_id = cursor.lastrowid
    conn.commit()

    chunk_ids: list[int] = []
    for index, chunk in enumerate(chunks):
        cursor = conn.execute(
            "INSERT INTO chunks "
            "(document_id, content, chunk_index, start_char, end_char, section, chars) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                doc_id,
                chunk.content,
                index,
                chunk.start_char,
                chunk.end_char,
                chunk.section,
                len(chunk.content),
            ),
        )
        chunk_ids.append(int(cursor.lastrowid))
    conn.commit()

    embeddings: list[list[float]] = []
    contents = [chunk.content for chunk in chunks]
    for offset in range(0, len(contents), BATCH_SIZE):
        embeddings.extend(embedder.embed(contents[offset : offset + BATCH_SIZE]))

    for chunk_id, vector in zip(chunk_ids, embeddings, strict=True):
        conn.execute(
            "INSERT INTO chunks_vec (chunk_id, embedding) VALUES (?, ?)",
            (chunk_id, _to_vec_bytes(vector)),
        )
    conn.commit()


def index_seed(conn: sqlite3.Connection, seed_dir: str | Path, embedder: Embedder) -> None:
    """Index ``*.md`` files in *seed_dir*; skip unchanged hashes; prune missing files."""
    directory = Path(seed_dir)
    if not directory.is_dir():
        raise FileNotFoundError(f"Seed directory does not exist: {directory}")

    files = [path for path in directory.iterdir() if path.is_file() and path.suffix in SUPPORTED_EXTENSIONS]
    for file_path in sorted(files):
        _index_file(conn, file_path, file_path.name, embedder)

    on_disk = {path.name for path in files}
    for row in conn.execute("SELECT id, source FROM documents").fetchall():
        if row["source"] not in on_disk:
            _remove_document(conn, row["id"])
