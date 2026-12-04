# doc-rag-agent (ai-portfolio)

[Polski](README.md) | **English**

Localhost PoC: a HIS analyst opens the question screen only with a valid token, asks a question, and gets a cited answer card or a refusal. This is not a production HIS — no accounts, roles, or hospital deployment.

## Seed corpus index

Before a cited-answer session, build the local index (`.data/retrieval.db`, gitignored):

```powershell
uv run python -m ai_portfolio.index
```

```bash
uv run python -m ai_portfolio.index
```

The same `OPENROUTER_API_KEY` (or `OPENAI_API_KEY` when the base URL is not OpenRouter) is used for **query embedding** in `search` and for the Completer. Offline indexing: `uv run python -m ai_portfolio.index --mock-embedder` (local experiments only; a live-model card still needs a key).

## Start (HTTP)

The app does **not** load `.env` by itself. Set secrets in the shell (or the uvicorn process environment). You may copy `.env.example` to a local `.env` as a reminder only — `.env` is not committed.

PowerShell:

```powershell
$env:AI_PORTFOLIO_TOKEN = "change-me"
$env:OPENROUTER_API_KEY = "sk-or-..."
uv run uvicorn ai_portfolio.web.app:app --host 127.0.0.1 --port 8000
```

bash:

```bash
export AI_PORTFOLIO_TOKEN=change-me
export OPENROUTER_API_KEY=sk-or-...
uv run uvicorn ai_portfolio.web.app:app --host 127.0.0.1 --port 8000
```

Open a session:

`http://127.0.0.1:8000/?token=change-me`

Replace `change-me` with the same secret as `AI_PORTFOLIO_TOKEN`. Missing or wrong `?token=` returns 401.

After a cited card you get a HITL panel: **Save note** (editable) or **Flag for review**, then Approve or Reject. After a refusal (“I don’t know”) only flag-for-review is available. Approve appends to `.data/hitl-log.md` (and SQLite `.data/hitl.db`); reject writes nothing and lets you try again. `/hitl/*` routes also require `?token=`.

For cited cards (query embedding in `search` plus Completer) set `OPENROUTER_API_KEY`. Default base URL is `https://openrouter.ai/api/v1` (`OPENROUTER_API_URL`). On that host, `OPENAI_API_KEY` alone is ignored. `OPENAI_API_KEY` works only when the base is not OpenRouter. Optional `OPENAI_CHAT_MODEL` (default `gpt-4o-mini`, with `openai/` prefix on OpenRouter).

Default uvicorn access logs record the full URL, including `?token=`. Fine on localhost; if you collect process logs, run uvicorn with `--no-access-log`.

## Offline eval (FR-010)

Versioned dataset: `evals/cited-answer.cases.json` (10–20 questions: cite + nonsense refuse). Three deterministic scorers: cite, grounding, search-used.

Mock (no network, CI):

```powershell
uv run ai-portfolio-eval --mode mock --yes
```

```bash
uv run ai-portfolio-eval --mode mock --yes
```

Live (paid Completer/Embedder; needs an index built **without** `--mock-embedder`, plus a cost confirm or `--yes`):

```powershell
uv run python -m ai_portfolio.index
uv run ai-portfolio-eval --mode live
```

Optional `--sync-langfuse` upserts cases into a Langfuse dataset (does not block the MVP). This is a portfolio PoC, not a complete hospital-grade quality system.

Cases marked `mock_only` (e.g. forced ungrounded `mock_prose`) run in mock mode only and are skipped in live.

## Request trace (Langfuse, optional)

Without `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` the app behaves as before (tracing is a no-op). With keys, every non-empty `POST /ask` creates a Langfuse tree: trace `ask` → spans `search_fts.gate` / `search` / `complete` (when invoked). Eval (`ai-portfolio-eval`) creates separate `eval.case` traces. Question text then leaves localhost (Langfuse Cloud or `LANGFUSE_BASE_URL`) — deliberate egress for an FR-011 / PoC screenshot, not a production HIS. Optional package: `uv sync --extra observability` (`langfuse>=4.15.2`). Optional `LANGFUSE_BASE_URL` (default Langfuse cloud) and `LANGFUSE_TRACING_ENVIRONMENT` (e.g. `development`) so local traces do not mix with production.

Why Langfuse: FR-011 / CV trace screenshot; without keys, CI and local PoC need no network. The Completer uses raw HTTP (OpenRouter), so instrumentation is manual (not a drop-in OpenAI SDK).
