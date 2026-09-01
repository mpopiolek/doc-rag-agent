<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Pierwsza odpowiedź z cytatem

- **Plan**: `context/changes/first-cited-answer/plan.md`
- **Scope**: Phase 2 of 3
- **Date**: 2026-09-01
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical 3 warnings 1 observation

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | WARNING |
| Scope Discipline | WARNING |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | PASS |

## Findings

### F1 — Completer i embedder idą przez OpenRouter, nie przez `api.openai.com` + `OPENAI_API_KEY`

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — realny kompromis; zatrzymaj się, żeby to przemyśleć
- **Dimension**: Plan Adherence
- **Location**: `src/ai_portfolio/openai_compat.py:16-25`, `src/ai_portfolio/cited_answer/completer.py:76-83`
- **Detail**: Plan fazy 2 wymaga `httpx` POST `https://api.openai.com/v1/chat/completions` z `OPENAI_API_KEY` (model z env, default `gpt-4o-mini`, bez tools). Implementacja woła `llm_api_base()` + `/chat/completions` (domyślnie OpenRouter) i przy hoście OpenRouter zwraca **tylko** `OPENROUTER_API_KEY` — samo `OPENAI_API_KEY` jest ignorowane. Chat Completions (nie Responses) i brak `tools` są zgodne. Extra: `openai_compat.py`, zmiana `retrieval/embeddings.py`, `.env.example`. Ręczne 2.3 („z kluczem API”) przy samym `OPENAI_API_KEY` dałoby „nie udało się złożyć odpowiedzi”, nie kartę.
- **Fix A ⭐ Recommended**: Dopisać addendum do planu i README: produkcja LLM/embeddingów to OpenRouter (`OPENROUTER_API_KEY`); `OPENAI_API_KEY` tylko gdy baza nie jest OpenRouter.
  - Strength: Kod i testy `test_openai_compat.py` już to opisują; nie ruszamy działającego klienta.
  - Tradeoff: Plan przestaje być wierny oryginalnemu kontraktowi OpenAI.
  - Confidence: HIGH — `.env.example` i commit p2 już to dokumentują w kodzie.
  - Blind spot: Nie weryfikowano żywego OpenRouter poza testami z mockiem.
- **Fix B**: Przywrócić fallback: na OpenRouter używać `OPENROUTER_API_KEY or OPENAI_API_KEY`.
  - Strength: Spełnia ręczne kryterium planu przy samym `OPENAI_API_KEY`.
  - Tradeoff: OpenRouter może odrzucić klucz OpenAI; dwa źródła sekretu.
  - Confidence: MEDIUM — zależy od tego, czy klucz w `OPENAI_API_KEY` to faktycznie klucz OpenRouter.
  - Blind spot: Nie sprawdzono, czy ten sam klucz działa na obu hostach.
- **Decision**: FIXED — via Fix A (addendum w plan.md i README; klient HTTP bez zmian)

### F2 — Bramka FTS przed hybrid `search` nie jest w planie

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Dimension**: Plan Adherence
- **Location**: `src/ai_portfolio/cited_answer/service.py:38-39`
- **Detail**: Plan: `search(query)` → cap 1–3 → Completer albo puste hity. Kod najpierw `search_fts(..., limit=1)` i przy pustym FTS zwraca `empty` bez Completera i bez hybrid search. Komentarz mówi, że to blokuje cytowanie niepowiązanego chunka na małym indeksie. Test „nonsens → odmowa” tego wymaga. Hybrid mógłby zwrócić hity wektorowe bez tokenu FTS.
- **Fix**: Zostaw bramkę i dopisz ją do planu jako świadomą decyzję (albo usuń i poluzuj test nonsensu).
- **Decision**: FIXED — bramka FTS zostaje; dopisana do planu (podejście + addendum fazy 2)

### F3 — HTMX nie wstawia partiala 422 przy pustym pytaniu

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — realny kompromis; zatrzymaj się, żeby to przemyśleć
- **Dimension**: Safety & Quality
- **Location**: `src/ai_portfolio/web/app.py:61-66`, `src/ai_portfolio/web/templates/question.html:25-31`
- **Detail**: Puste pytanie zwraca `empty_question.html` ze statusem **422** (dozwolone w planie; search nie jest wołany). HTMX 2 domyślnie nie swapuje odpowiedzi 4xx, więc `#answer` zostaje puste/stare, a wskaźnik znika. TestClient widzi body; analityk w przeglądarce — nie.
- **Fix A ⭐ Recommended**: Zwracać ten sam partial ze statusem **200**.
  - Strength: HTMX wstawi „Podaj treść pytania.” bez konfiguracji; nadal bez search.
  - Tradeoff: 200 na walidacji jest mniej REST-owe.
  - Confidence: HIGH — plan wprost dopuszcza „ten sam partial” obok 422.
  - Blind spot: Nie sprawdzono w przeglądarce w tym przeglądzie.
- **Fix B**: Zostawić 422 i nauczyć HTMX swapować 422 (`htmx.config.responseHandling`).
  - Strength: HTTP zostaje 422.
  - Tradeoff: Konfiguracja HTMX łatwo się rozjedzie z innymi błędami.
  - Confidence: MEDIUM — trzeba utrzymać konfigurację przy upgrade HTMX.
  - Blind spot: Nie sprawdzono dokładnej tabeli `responseHandling` tej wersji CDN.
- **Decision**: FIXED — via Fix A (partial pustego pytania ze statusem 200)

### F4 — Synchroniczny Completer w `async def ask` blokuje event loop

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Dimension**: Safety & Quality
- **Location**: `src/ai_portfolio/web/app.py:58-79`
- **Detail**: Handler jest `async`, ale `answer_question` i `httpx.Client` (timeout 45 s, w budżecie 30–60 s z planu) są synchroniczne. Na jednym workerze uvicorn inne requesty z tokenem czekają. Akceptowalne na localhost PoC.
- **Fix**: Zmienić na zwykły `def ask` (threadpool Starlette) albo `asyncio.to_thread`, gdy sesja wyjdzie poza jednego użytkownika.
- **Decision**: FIXED — `def ask` (Starlette threadpool) zamiast `async def ask`
