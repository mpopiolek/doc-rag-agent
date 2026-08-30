from __future__ import annotations

from ai_portfolio.cited_answer.completer import OpenAICompleter
from ai_portfolio.openai_compat import llm_api_base, llm_extra_headers, llm_model
from ai_portfolio.retrieval.embeddings import OpenAIEmbedder


def test_openrouter_base_and_model_prefix(monkeypatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_URL", "https://openrouter.ai/api/v1")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.delenv("OPENAI_CHAT_MODEL", raising=False)
    monkeypatch.delenv("OPENROUTER_HTTP_REFERER", raising=False)
    monkeypatch.delenv("OPENROUTER_APP_NAME", raising=False)

    assert llm_api_base() == "https://openrouter.ai/api/v1"
    assert llm_model("gpt-4o-mini") == "openai/gpt-4o-mini"

    completer = OpenAICompleter()
    assert completer.endpoint == "https://openrouter.ai/api/v1/chat/completions"
    assert completer.model == "openai/gpt-4o-mini"
    assert completer.api_key == "sk-or-test"

    embedder = OpenAIEmbedder()
    assert embedder.endpoint == "https://openrouter.ai/api/v1/embeddings"
    assert embedder.model == "openai/text-embedding-3-small"

    headers = llm_extra_headers()
    assert headers["HTTP-Referer"] == "http://127.0.0.1:8000"
    assert headers["X-Title"] == "doc-rag-agent"


def test_strips_quotes_and_ignores_openai_key_on_openrouter(monkeypatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_URL", "https://openrouter.ai/api/v1")
    monkeypatch.setenv("OPENROUTER_API_KEY", '"sk-or-quoted"')
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-should-not-win")
    from ai_portfolio.openai_compat import llm_api_key

    assert llm_api_key() == "sk-or-quoted"
