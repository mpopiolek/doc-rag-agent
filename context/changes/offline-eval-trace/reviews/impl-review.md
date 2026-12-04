<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Offline eval i ślad żądania — plan implementacji

- **Plan**: context/changes/offline-eval-trace/plan.md
- **Scope**: Phase 4 of 4 (full plan — all phases complete)
- **Date**: 2026-12-04
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical 3 warnings 4 observations

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | WARNING |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | PASS |

## Findings

### F1 — Nieplanowany skill Langfuse + skills-lock.json

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Scope Discipline
- **Location**: .agents/skills/langfuse/**; skills-lock.json
- **Detail**: Zakres commitów c0a18a6..045c1f6 zawiera tracked `.agents/skills/langfuse/` (SKILL.md + references) oraz wpis `langfuse` w `skills-lock.json`. Żaden z tych plików nie jest w Changes Required Fazy 1–4 ani w addendumach. Nie wpływa na runtime MVP (dev/agent affordance), ale rozszerza diff poza plan.
- **Fix A ⭐ Recommended**: Udokumentować w planie / Notes zmiany jako addendum (skill pomocniczy przy instrumentacji Langfuse), bez zmian w kodzie produktu.
  - Strength: Zachowuje użyteczny skill; plan pozostaje źródłem prawdy dla zakresu.
  - Tradeoff: Plan lekko „żyje” po implementacji.
  - Confidence: HIGH — wzorzec addendum już użyty dla question.html w Fazie 1.
  - Blind spot: Nie sprawdzano, czy skill był wymagany do decyzji implementacyjnych.
- **Fix B**: Usunąć skill i wpis lock z tego change (przenieść poza change / osobny commit chore).
  - Strength: Ścisła dyscyplina zakresu planu.
  - Tradeoff: Traci lokalną dokumentację Langfuse dla agentów.
  - Confidence: MEDIUM — skill jest nieszkodliwy runtime-owo.
  - Blind spot: Czy inne lokalne workflow już na niego polegają.
- **Decision**: Fixed via Fix A

### F2 — Kruche wyjątki w opcjonalnym syncu Langfuse dataset

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/eval/dataset_sync.py:61-65, 86-93
- **Detail**: (1) Po `TypeError` na `create_dataset_item(..., id=…)` fallback jest poza `except Exception → DatasetSyncError` — surowy wyjątek omija `eval_cli` (łapie tylko `DatasetSyncError`) i może dać traceback zamiast exit 1. (2) `_ensure_dataset` loguje i ignoruje *wszystkie* błędy `create_dataset` jako „może już istnieć”, w tym auth/network — sync potem pada nieczytelnie na itemach. Ścieżka opcjonalna (`--sync-langfuse`); nie psuje `/ask` ani mock eval.
- **Fix A ⭐ Recommended**: Opakować fallback create_item w ten sam DatasetSyncError; przy create_dataset re-raise chyba że błąd jasno oznacza „already exists”.
  - Strength: CLI zawsze kończy się kontrolowanym kodem; łatwiejsza diagnostyka.
  - Tradeoff: Kilka linii w nice-to-have syncu.
  - Confidence: HIGH — `eval_cli` już oczekuje DatasetSyncError.
  - Blind spot: Nie odpalano żywego syncu przeciwko realnemu SDK w tym przeglądzie.
- **Fix B**: Zostawić jak jest; sync i tak jest opcjonalny / deferred-ok w planie.
  - Strength: Zero pracy przed archiwizacją.
  - Tradeoff: Pierwszy realny `--sync-langfuse` przy złym SDK/auth może zaskoczyć tracebackiem.
  - Confidence: MEDIUM — OK tylko jeśli sync rzadko używany.
  - Blind spot: Zachowanie konkretnych wersji langfuse SDK.
- **Decision**: Fixed via Fix A

### F3 — `build_mock_index` bezwarunkowo usuwa istniejący `db_path`

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/eval/runner.py:71-72
- **Detail**: `build_mock_index` robi `path.unlink()` na każdym istniejącym `db_path` przed reindexem. CLI mock bez `--db` używa temp (bezpieczne); caller podający prawdziwą ścieżkę indeksu przez API traci plik bez potwierdzenia. Brak migracji schematu retrieval — ale destrukcja pliku SQLite jest realna przy złym wywołaniu.
- **Fix**: Odmawiać nadpisania nie-temp ścieżki bez `force=True`, albo unlink tylko plików utworzonych przez ten helper (temp).
- **Decision**: FIXED

### F4 — Ręczne kroki Langfuse / live bez artefaktu w repo

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: N/A (Progress 2.4, 4.3, 4.4); change.md Notes
- **Detail**: Progress `[x]` dla 2.4 / 4.3 / 4.4. Diff i testy potwierdzają CallLog/span names; mock eval i CLI --help przeszły w tym przeglądzie. Notes mają follow-up dla 2.4 (screenshot przy LANGFUSE_*). Brak w-repo dowodu dla UI tree / live run (4.3/4.4).
- **Fix**: Przy kolejnym runie z kluczami / live dołączyć krótką notatkę lub screenshot do Notes (domknąć follow-up 2.4 + analogicznie 4.3/4.4).
- **Decision**: FIXED (Langfuse UI + live eval 2026-12-04; live 13/14 — cite-skier-ungrounded mock-only)

### F5 — Pełne `prose` w output root spanu `ask`

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/web/app.py:215-223
- **Detail**: `root.update` wysyła pełne `prose` (+ kind / hit_count). Phase-2 zaakceptował pełne `question` w input jako PoC; output root też egressuje treść odpowiedzi. README ostrzega o egress poza localhost.
- **Fix**: Zostawić na PoC/FR-011; przy twardszej polityce ograniczyć do `kind` + `prose_len` / hash.
- **Decision**: FIXED (output uses prose_len, not full prose)

### F6 — Sticky `_import_failed` + brak locka przy init klienta

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/tracing/init.py:24-46
- **Detail**: Każdy Exception przy konstrukcji klienta ustawia `_import_failed` na życie procesu (celowy soft-fail z triage Fazy 1) — transient SDK/network wyłącza ślad do restartu. `_client` / `_import_failed` bez `threading.Lock`; eval `ThreadPoolExecutor` przy live+Langfuse może wyścigować pierwsze `is_tracing_active()`. Dla PoC concurrency=2 ryzyko niskie; nie psuje odpowiedzi produktu.
- **Fix A ⭐ Recommended**: Zostawić sticky disable dla ImportError/złej konfiguracji; dodać Lock i ewentualnie retry tylko dla transient init.
  - Strength: Domknięcie residual race bez cofania soft-fail.
  - Tradeoff: Lekka złożoność w cienkim wrapperze.
  - Confidence: MEDIUM — race nie zreprodukowano w tym przeglądzie.
  - Blind spot: Zachowanie konkretnego SDK przy równoległym get_client().
- **Fix B**: Init Langfuse raz w wątku rodzica przed `submit` workerów eval.
  - Strength: Zero locka w tracing/; eval kontroluje kolejność.
  - Tradeoff: Nie chroni innych przyszłych callerów wielowątkowych.
  - Confidence: HIGH dla ścieżki eval.
  - Blind spot: Inne wejścia poza runnerem.
- **Decision**: Fixed via Fix A

### F7 — Mock dataset nie stresuje scorera grounding end-to-end

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: evals/cited-answer.cases.json; src/ai_portfolio/eval/runner.py:92-95
- **Detail**: Brak `mock_prose` w cases — domyślny MockCompleter nie wstawia identyfikatorów ADM/path, więc `score_grounding` na cited mock jest praktycznie „za darmo”. Unit testy scorerów pokrywają grounding; smoke mock PASS nie dowodzi gate’u na realistycznej prozie.
- **Fix**: Dodać 1–2 cited cases z `mock_prose` celowo pass/fail grounding (opcjonalnie poza MVP miksem).
- **Decision**: FIXED

## Automated verification (this review)

| Check | Result |
|-------|--------|
| `uv run pytest` | PASS — 90 passed |
| `uv run ai-portfolio-eval --mode mock --yes` | PASS — 12/12, exit 0 |
| `uv run ai-portfolio-eval --help` | PASS — mock\|live, --yes, --sync-langfuse |
| `web/` imports `retrieval` | PASS — none |
| Dataset size | PASS — 12 cases (10–20) |

## Plan adherence summary

- Phases 1–4: 13/13 planned items MATCH; 0 DRIFT; 0 MISSING.
- Out-of-scope boundaries held (no tool-loop, no session trace UI, no OTel, no Playwright, soft langfuse extra only).
- Prior phase-1/2 triage (soft-fail Langfuse, env strip, assert→guard, double-submit addendum, enter-based CallLog docs) verified present in HEAD.
