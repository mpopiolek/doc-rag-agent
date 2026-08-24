from __future__ import annotations

import argparse
import os
from pathlib import Path

from ai_portfolio.retrieval.db import DEFAULT_DB_PATH, init_db
from ai_portfolio.retrieval.embeddings import MockEmbedder, OpenAIEmbedder
from ai_portfolio.retrieval.indexer import index_seed

DEFAULT_SEED_DIR = Path(__file__).resolve().parents[2] / "data" / "seed"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Index the HIS seed corpus into local SQLite.")
    parser.add_argument(
        "--db",
        default=os.environ.get("AI_PORTFOLIO_DB", str(DEFAULT_DB_PATH)),
        help="SQLite database path (default: .data/retrieval.db)",
    )
    parser.add_argument(
        "--seed-dir",
        default=os.environ.get("AI_PORTFOLIO_SEED_DIR", str(DEFAULT_SEED_DIR)),
        help="Directory of .md seed files",
    )
    parser.add_argument(
        "--mock-embedder",
        action="store_true",
        help="Use a deterministic local embedder (no API key, for tests and offline runs)",
    )
    args = parser.parse_args(argv)

    embedder = MockEmbedder() if args.mock_embedder else OpenAIEmbedder()
    conn = init_db(args.db)
    try:
        index_seed(conn, args.seed_dir, embedder)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
