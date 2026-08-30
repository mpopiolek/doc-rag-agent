from __future__ import annotations

import hashlib
from typing import Protocol

import httpx

from ai_portfolio.openai_compat import llm_api_base, llm_api_key, llm_extra_headers, llm_model
from ai_portfolio.retrieval.db import EMBEDDING_DIM

EMBEDDING_MODEL = "text-embedding-3-small"


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one 1536-d vector per input text, in the same order."""


class MockEmbedder:
    """Deterministic stand-in so indexing and tests never call the network."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            vectors.append([((digest[i % 32] / 255.0) * 2.0) - 1.0 for i in range(EMBEDDING_DIM)])
        return vectors


class OpenAIEmbedder:
    def __init__(
        self,
        endpoint: str | None = None,
        model: str = EMBEDDING_MODEL,
    ) -> None:
        self.api_key = llm_api_key()
        self.endpoint = endpoint or f"{llm_api_base()}/embeddings"
        self.model = llm_model(model)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not self.api_key:
            raise RuntimeError("OPENROUTER_API_KEY or OPENAI_API_KEY is not set")

        with httpx.Client(timeout=120.0) as client:
            response = client.post(
                self.endpoint,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                    **llm_extra_headers(),
                },
                json={"model": self.model, "input": texts},
            )

        payload = response.json()
        if payload.get("error"):
            err = payload["error"]
            message = err.get("message") if isinstance(err, dict) else str(err)
            raise RuntimeError(f"Embedding error: {message}")

        items = sorted(payload["data"], key=lambda row: row["index"])
        vectors = [item["embedding"] for item in items]
        for vector in vectors:
            if len(vector) != EMBEDDING_DIM:
                raise RuntimeError(f"Expected embedding dim {EMBEDDING_DIM}, got {len(vector)}")
        return vectors
