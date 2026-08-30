from __future__ import annotations

import os
from collections.abc import Sequence
from typing import Protocol

import httpx

from ai_portfolio.openai_compat import llm_api_base, llm_api_key, llm_extra_headers, llm_model
from ai_portfolio.retrieval.models import Hit

DEFAULT_CHAT_MODEL = "gpt-4o-mini"
CHAT_MODEL_ENV = "OPENAI_CHAT_MODEL"
COMPLETER_TIMEOUT_SECONDS = 45.0

SYSTEM_PROMPT = (
    "Odpowiadasz analitykowi HIS wyłącznie na podstawie podanych fragmentów procedur. "
    "Zwróć tylko prozę po polsku. Nie dodawaj listy cytatów. Nie wymyślaj pól ani ścieżek."
)


class CompleterError(Exception):
    """Raised when the chat completion cannot be obtained."""


def _choice_text(payload: dict) -> str:
    choices = payload.get("choices") or []
    if not choices or not isinstance(choices[0], dict):
        return ""
    choice = choices[0]
    message = choice.get("message") or {}
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str) and content.strip():
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str) and item.strip():
                parts.append(item)
            elif isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    parts.append(text)
        joined = "".join(parts).strip()
        if joined:
            return joined
    fallback = choice.get("text")
    if isinstance(fallback, str) and fallback.strip():
        return fallback
    return ""


class Completer(Protocol):
    def complete(self, question: str, hits: Sequence[Hit]) -> str:
        """Return prose grounded in ``hits``. Must not call tools."""


class MockCompleter:
    """Deterministic stand-in so tests never call the network."""

    def __init__(self, prose: str = "Oto odpowiedź na podstawie cytowanych procedur.") -> None:
        self.prose = prose
        self.calls: list[tuple[str, tuple[Hit, ...]]] = []

    def complete(self, question: str, hits: Sequence[Hit]) -> str:
        self.calls.append((question, tuple(hits)))
        return self.prose


class OpenAICompleter:
    def __init__(
        self,
        endpoint: str | None = None,
        model: str | None = None,
    ) -> None:
        self.api_key = llm_api_key()
        self.endpoint = endpoint or f"{llm_api_base()}/chat/completions"
        raw_model = model or os.environ.get(CHAT_MODEL_ENV, "").strip() or DEFAULT_CHAT_MODEL
        self.model = llm_model(raw_model)

    def complete(self, question: str, hits: Sequence[Hit]) -> str:
        if not self.api_key:
            raise CompleterError("OPENROUTER_API_KEY or OPENAI_API_KEY is not set")

        fragments = "\n\n".join(
            f"[{hit.source} {hit.start_char}-{hit.end_char}]\n{hit.content}" for hit in hits
        )
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Pytanie:\n{question}\n\nFragmenty:\n{fragments}",
                },
            ],
        }
        try:
            with httpx.Client(timeout=COMPLETER_TIMEOUT_SECONDS) as client:
                response = client.post(
                    self.endpoint,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {self.api_key}",
                        **llm_extra_headers(),
                    },
                    json=body,
                )
        except httpx.HTTPError as exc:
            raise CompleterError("Completion request failed") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise CompleterError("Completion response is not JSON") from exc

        if not isinstance(payload, dict):
            raise CompleterError("Completion response is not an object")

        if payload.get("error") or response.status_code >= 400:
            err = payload.get("error")
            if isinstance(err, dict):
                message = err.get("message") or str(err)
            elif err:
                message = str(err)
            else:
                message = f"HTTP {response.status_code}"
            raise CompleterError(f"Completion error: {message}")

        text = _choice_text(payload)
        if not text:
            raise CompleterError("Empty completion")
        return text
