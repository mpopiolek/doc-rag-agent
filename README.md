# doc-rag-agent (ai-portfolio)

**Polski** | [English](README.en.md)

PoC na localhost: analityk HIS otwiera ekran pytania tylko z ważnym tokenem, zadaje pytanie i dostaje kartę z cytatem albo odmowę. To nie jest produkcja HIS — bez kont, ról i bez wdrożenia szpitalnego.

## Indeks korpusu seed

Przed sesją z kartą cytatu zbuduj lokalny indeks (plik `.data/retrieval.db`, poza gitem):

```powershell
uv run python -m ai_portfolio.index
```

```bash
uv run python -m ai_portfolio.index
```

To samo `OPENROUTER_API_KEY` (albo `OPENAI_API_KEY` gdy baza nie jest OpenRouter) służy do **embeddingu zapytania** w `search` i do Completera. Indeksowanie bez sieci: `uv run python -m ai_portfolio.index --mock-embedder` (tylko do lokalnych prób; karta z żywym modelem nadal potrzebuje klucza).

## Start (HTTP)

Aplikacja **nie** ładuje `.env` sama. Ustaw sekrety w powłoce (albo w środowisku procesu uvicorn), potem skopiuj `.env.example` do lokalnego `.env` tylko jako notatkę — plik `.env` nie trafia do gita.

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

Otwórz sesję:

`http://127.0.0.1:8000/?token=change-me`

Zamień `change-me` na ten sam sekret co w `AI_PORTFOLIO_TOKEN`. Bez `?token=` albo ze złym tokenem serwer zwraca 401.

Po karcie cytatu widać panel HITL: **Zapisz notatkę** (możesz poprawić treść) albo **Oznacz do przeglądu**, potem Zatwierdź albo Odrzuć. Po odmowie („nie wiem”) jest tylko oznaczenie do przeglądu. Zatwierdzenie dopisuje wpis do `.data/hitl-log.md` (i SQLite `.data/hitl.db`); odrzucenie nic nie zapisuje i pozwala spróbować ponownie. Trasy `/hitl/*` też wymagają `?token=`.

Do karty z cytatami (embedding zapytania w `search` oraz Completer) ustaw `OPENROUTER_API_KEY`. Domyślna baza to `https://openrouter.ai/api/v1` (`OPENROUTER_API_URL`). Przy tym hoście samo `OPENAI_API_KEY` nie wystarczy — aplikacja go ignoruje. `OPENAI_API_KEY` działa tylko gdy baza nie jest OpenRouter. Opcjonalnie `OPENAI_CHAT_MODEL` (domyślnie `gpt-4o-mini`, z prefiksem `openai/` na OpenRouter).

Domyślny access log uvicornu zapisuje pełny URL, w tym `?token=`. Na localhost to akceptowalne; jeśli zbierasz logi procesu, uruchom uvicorn z `--no-access-log`.

## Offline eval (FR-010)

Dataset wersjonowany: `evals/cited-answer.cases.json` (10–20 pytań: cytat + nonsense refuse). Trzy scorery deterministyczne: cite, grounding, search-used.

Mock (bez sieci, CI):

```powershell
uv run ai-portfolio-eval --mode mock --yes
```

```bash
uv run ai-portfolio-eval --mode mock --yes
```

Live (płatne Completer/Embedder; wymaga indeksu zbudowanego **bez** `--mock-embedder`, potwierdzenia kosztów albo `--yes`):

```powershell
uv run python -m ai_portfolio.index
uv run ai-portfolio-eval --mode live
```

Opcjonalnie `--sync-langfuse` upsertuje cases do datasetu Langfuse (nie blokuje MVP). To PoC portfolio, nie kompletny system jakości szpitalnej.

Cases z `mock_only` (np. wymuszony ungrounded `mock_prose`) lecą tylko w mocku; live je pomija.

## Ślad żądania (Langfuse, opcjonalnie)

Bez `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` aplikacja działa jak dotychczas (ślad jest no-op). Z kluczami każde niepuste `POST /ask` tworzy w Langfuse tree: trace `ask` → spany `search_fts.gate` / `search` / `complete` (gdy wołane). Eval (`ai-portfolio-eval`) tworzy osobne trace’e `eval.case`. Treść pytania i odpowiedzi wychodzi wtedy poza localhost (do Langfuse Cloud albo `LANGFUSE_BASE_URL`) — świadomy egress na potrzeby screenshotu FR-011 / PoC, nie produkcyjny HIS. Paczka jest opcjonalna: `uv sync --extra observability` (`langfuse>=4.15.2`). Opcjonalnie `LANGFUSE_BASE_URL` (domyślnie chmura Langfuse) oraz `LANGFUSE_TRACING_ENVIRONMENT` (np. `development`), żeby lokalne ślady nie mieszały się z produkcją.

Dlaczego Langfuse: screenshot śladu pod FR-011 / CV; bez kluczy CI i lokalny PoC nie wymagają sieci. Completer idzie przez surowy HTTP (OpenRouter), więc instrumentacja jest ręczna (nie drop-in OpenAI SDK).
