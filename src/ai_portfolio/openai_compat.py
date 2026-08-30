from __future__ import annotations

import os

DEFAULT_OPENROUTER_API_URL = "https://openrouter.ai/api/v1"
OPENROUTER_API_URL_ENV = "OPENROUTER_API_URL"


def _env_value(name: str) -> str:
    raw = os.environ.get(name, "").strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in {'"', "'"}:
        return raw[1:-1].strip()
    return raw


def llm_api_base() -> str:
    raw = _env_value(OPENROUTER_API_URL_ENV) or DEFAULT_OPENROUTER_API_URL
    return raw.rstrip("/")


def llm_api_key() -> str:
    openrouter_key = _env_value("OPENROUTER_API_KEY")
    if "openrouter.ai" in llm_api_base():
        return openrouter_key
    return openrouter_key or _env_value("OPENAI_API_KEY")


def llm_model(name: str) -> str:
    trimmed = name.strip()
    if "/" in trimmed:
        return trimmed
    return f"openai/{trimmed}"


def llm_extra_headers() -> dict[str, str]:
    referer = (
        os.environ.get("OPENROUTER_HTTP_REFERER", "").strip() or "http://127.0.0.1:8000"
    )
    title = os.environ.get("OPENROUTER_APP_NAME", "").strip() or "doc-rag-agent"
    return {
        "HTTP-Referer": referer,
        "X-Title": title,
        "X-OpenRouter-Title": title,
    }
