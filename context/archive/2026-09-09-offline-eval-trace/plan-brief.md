# Offline eval i ślad żądania — Krótki plan

> Pełny plan: `context/changes/offline-eval-trace/plan.md`

## Co i dlaczego

Autorka ma uruchomić offline eval na 10–20 pytaniach (cytat obowiązkowy, brak zmyślenia, użycie search) i zobaczyć ślad żądania ze spanami narzędzi (FR-010, FR-011 / S-04). Bez tego zdanie w CV o jakości retrieval i obserwowalności jest puste, a eval „ślepy”.

## Punkt wyjścia

Działa sesja cytatu/odmowy/HITL: `POST /ask` → `answer_question` (FTS → hybrid search → Completer → grounding). Brak Langfuse, datasetu eksperymentalnego i CLI eval; wcześniejsze change’e świadomie odłożyły to do S-04. Produkt nie ma pętli tool-calli LLM — search to wywołanie biblioteki.

## Pożądany stan końcowy

Po pytaniu w UI (z kluczami) w Langfuse widać tree `ask` → `search` / `complete`. Offline: `ai-portfolio-eval --mode mock --yes` na lokalnym JSON ≥10 wypisuje trzy scorery i przechodzi w CI. Live z confirm; README opisuje jak to odtworzyć.

## Kluczowe podjęte decyzje

| Decyzja | Wybór | Dlaczego (1 zdanie) | Źródło |
| --- | --- | --- | --- |
| Zakres S-04 | Ślad + offline eval razem | Oba FR są must i zależą od siebie | Plan |
| Backend śladu | Langfuse (no-op bez kluczy) | Wzorzec z kursu + screenshot pod CV | Plan |
| Tool spany | Bibliotekowe `search` / `complete` | Bez przebudowy na agent loop | Plan |
| Dataset | Lokalny JSON 10–20 + runner | Wersja w git, jak `03_01_evals` | Plan |
| Scorery | Heurystyki must; LLM-judge później | Tanie, powtarzalne, reuse grounding | Plan |
| Uruchamianie | CLI argparse + confirm; concurrency ~2 | Jak `index.py` / kurs | Plan |
| CI vs live | Mock default + live opcjonalnie | Pytest bez sekretów | Plan |
| Priorytet MVP | Trace + ≥10 + 3 scorery + README; sync Langfuse nice-to-have | Najcieńszy domyk obu FR | Plan |

## Zakres

**W zakresie:** sync tracing Langfuse, CallLog, instrumentacja `/ask` + `answer_question`, dataset JSON, CLI mock/live, trzy scorery, docs/env.

**Poza zakresem:** agent tool-loop, ekran śladu w UI, OTel, Playwright, zmiany cite/HITL/seed ranking, LLM-judge jako must.

## Architektura / Podejście

```
/ask (trace ask + flush)
  └─ answer_question
       ├─ search_fts.gate (span)
       ├─ search (span) → CallLog
       └─ complete (span)
ai-portfolio-eval → load JSON → answer_question × N → scorers → raport
```

## Fazy w skrócie

| Faza | Co dostarcza | Kluczowe ryzyko |
| --- | --- | --- |
| 1. Szkielet śladu | Root trace + no-op | Flush / soft-import psuje testy |
| 2. Spany + CallLog | Dzieci search/complete | Podwójne FTS myli search_used |
| 3. Eval mock | Dataset ≥10 + CLI + scorery | Zbyt wąski dataset vs seed |
| 4. Live + docs | Live confirm, README, opc. sync | Koszt API / sync odciąga od MVP |

**Wymagania wstępne:** S-01 done (indeks + `answer_question`); konto Langfuse do ręcznej weryfikacji śladu.
**Szacowany wysiłek:** ~3–4 sesje w 4 fazach.

## Otwarte ryzyka i założenia

- Soft-import langfuse musi nie łamać CI bez paczki/kluczy.
- „Tool span” w CV trzeba uczciwie opisać jako instrumentację biblioteki, nie tool-calle modelu.
- Sync datasetu Langfuse może zostać odłożony, jeśli live+docs zajmą budżet.

## Kryteria sukcesu (podsumowanie)

- Mock eval ≥10 cases przechodzi trzy scorery bez sieci.
- Z Langfuse widać request ze spanami search/complete.
- README wystarcza do odtworzenia dowodu pod CV.
