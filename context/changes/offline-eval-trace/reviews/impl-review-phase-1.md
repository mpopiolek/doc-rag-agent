<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Offline eval i ślad żądania — Faza 1

- **Plan**: context/changes/offline-eval-trace/plan.md
- **Scope**: Phase 1 of 4
- **Date**: 2026-09-15
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical 4 warnings 3 observations

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | WARNING |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | WARNING |
| Success Criteria | PASS |

## Findings

### F1 — Błędy Langfuse mogą zepsuć POST /ask

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/tracing/init.py:24-33; src/ai_portfolio/web/app.py:187-257
- **Detail**: Soft-import łapie tylko `ImportError`. Konstrukcja klienta (`get_client()` / `Langfuse()`) oraz `with_trace` / `root.update` / exit leżą na ścieżce `/ask` bez izolacji. Przy ustawionych kluczach awaria SDK/OTel zamienia opcjonalną obserwowalność w błąd odpowiedzi. Bez kluczy ścieżka jest no-op i bezpieczna.
- **Fix A ⭐ Recommended**: Opakować init klienta i operacje spanów w best-effort `try/except Exception` (log + no-op / `yield None`); nigdy nie propagować do HTML odpowiedzi.
  - Strength: Zachowuje FR-011 gdy Langfuse działa; chroni produkt gdy nie.
  - Tradeoff: Ukrywa awarie śladu (wymaga logów/monitoringu).
  - Confidence: HIGH — wzorzec „opcjonalna zależność nie psuje requestu” jest w planie (no-op).
  - Blind spot: Nie testowano żywego SDK z celowo złymi kluczami w tym przeglądzie.
- **Fix B**: Zostawić fail-fast przy aktywnych kluczach (jawny sygnał misconfig).
  - Strength: Szybko widać złą konfigurację lokalnie.
  - Tradeoff: `/ask` przestaje działać przez obserwowalność — sprzeczne z duchem no-op.
  - Confidence: MEDIUM — OK tylko jeśli autor zawsze ma poprawne klucze.
  - Blind spot: Brak osobnego health-checka Langfuse.
- **Decision**: Fixed via Fix A

### F2 — Nieplanowana poprawka double-submit w question.html

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Scope Discipline
- **Location**: src/ai_portfolio/web/templates/question.html; tests/web/test_question_screen.py
- **Detail**: Commit `c0a18a6` dodaje `hx-disabled-elt`, `hx-sync`, JS blokujący natywny POST i duplikaty historii — poza Changes Required Fazy 1. Commit message łączy to z duplikacją sesji i trace’ów; funkcjonalnie sensowne, ale poza listą plików planu.
- **Fix A ⭐ Recommended**: Udokumentować jako addendum do planu Fazy 1 (powód: unikanie podwójnych trace `ask`).
  - Strength: Zachowuje poprawkę; plan pozostaje źródłem prawdy.
  - Tradeoff: Plan lekko „żyje” po implementacji.
  - Confidence: HIGH — repo regularnie dopina odkryty zakres addendami.
  - Blind spot: Nie zweryfikowano ręcznie double-click w przeglądarce w tym przeglądzie.
- **Fix B**: Wydzielić do osobnej change / follow-up i cofnąć z commitowego zakresu przeglądu (tylko dokumentacyjnie, kod już w HEAD).
  - Strength: Ścisła dyscyplina zakresu planu.
  - Tradeoff: Sztuczne rozdzielanie powiązanej poprawki UX/trace.
  - Confidence: LOW — kod już jest i chroni FR-011 przed śmieciowymi duplikatami.
  - Blind spot: Regresja double-submit wróciłaby przy revertcie.
- **Decision**: Fixed via Fix A

### F3 — Wykrywanie LANGFUSE_* bez strip/normalize

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: src/ai_portfolio/tracing/init.py:10-14
- **Detail**: `_keys_present()` używa surowego `os.environ.get` bez `.strip()`. Sąsiednie moduły (`openai_compat._env_value`, `web/gate.env_token`) normalizują wartości. Whitespace-only / cudzysłowy mogą fałszywie aktywować tracing i wywalić init klienta.
- **Fix**: Użyć tego samego strip/unquote helpera co reszta projektu dla `LANGFUSE_*`.
- **Decision**: FIXED

### F4 — `assert` na ścieżce obserwowalności

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: src/ai_portfolio/tracing/spans.py:45,79
- **Detail**: `assert client is not None` po `is_tracing_active()`. Przy `-O` assert znika; reszta kodu preferuje jawne guardy zamiast assert na ścieżce requestu.
- **Fix**: Zastąpić `if client is None: yield None; return`.
- **Decision**: FIXED (already applied with F1 Fix A)

### F5 — Pełny tekst pytania i odpowiedzi w payloadzie Langfuse

- **Severity**: 📝 OBSERVATION
- **Impact**: 🔬 HIGH — architectural stakes; think carefully before deciding
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/web/app.py:188-218
- **Detail**: Plan wymaga `input=…` na root trace; implementacja dodatkowo zapisuje pełne `result.prose` w `output`. To egress do Langfuse (cloud lub `LANGFUSE_BASE_URL`) — zgodne z FR-011, ale realna powierzchnia danych w domenie HIS/proceduralnej.
- **Fix A ⭐ Recommended**: Zostawić pełny tekst na PoC + jawna nota w README (co wychodzi z hosta).
  - Strength: Screenshot/demo FR-011 czytelny; plan + PRD tego oczekują.
  - Tradeoff: Pełna treść opuszcza localhost.
  - Confidence: HIGH — to jest cel Fazy 1/FR-011.
  - Blind spot: Brak formalnej polityki retencji Langfuse w repo.
- **Fix B**: Domyślnie logować `kind` + `hit_count` (+ skrót/hash prose); pełny tekst za flagą.
  - Strength: Mniejszy egress by default.
  - Tradeoff: Słabszy screenshot bez dodatkowej flagi.
  - Confidence: MEDIUM — wychodzi poza wąski kontrakt Fazy 1.
  - Blind spot: Nie sprawdzono czy scorery później potrzebują prose w Langfuse.
- **Decision**: Fixed via Fix A

### F6 — Sync `flush()` na każdym niepustym /ask (gdy aktywne)

- **Severity**: 📝 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/web/app.py:256-257
- **Detail**: Plan wymaga `flush()` w `finally`. Przy aktywnych kluczach dodaje synchroniczne I/O do każdego `/ask` — OK dla PoC/screenshot, potencjalny koszt pod obciążeniem.
- **Fix**: Zaakceptować w Fazie 1; ewentualnie tło/flush tylko w skryptach w późniejszej fazie lub notatka w README.
- **Decision**: ACCEPTED (Phase 1 PoC; plan requires sync flush)

### F7 — Podwójna deklaracja dependency `observability`

- **Severity**: 📝 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: pyproject.toml:26-37
- **Detail**: `langfuse` jest i w `[project.optional-dependencies].observability`, i w `[dependency-groups].observability`. README reklamuje obie formy instalacji — ryzyko rozjazdu wersji.
- **Fix**: Jedna kanoniczna deklaracja + jedna ścieżka instalacji w README (albo jawne uzasadnienie obu).
- **Decision**: FIXED
