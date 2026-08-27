from __future__ import annotations

import hmac
import os

TOKEN_ENV = "AI_PORTFOLIO_TOKEN"
TOKEN_QUERY = "token"


def env_token() -> str:
    return os.environ.get(TOKEN_ENV, "").strip()


def tokens_match(provided: str | None, secret: str) -> bool:
    if not secret or provided is None:
        return False
    provided_bytes = provided.encode("utf-8")
    secret_bytes = secret.encode("utf-8")
    if len(provided_bytes) != len(secret_bytes):
        return False
    return hmac.compare_digest(provided_bytes, secret_bytes)
