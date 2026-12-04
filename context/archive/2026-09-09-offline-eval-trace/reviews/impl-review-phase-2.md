<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Offline eval i ślad żądania — Faza 2

- **Plan**: context/changes/offline-eval-trace/plan.md
- **Scope**: Phase 2 of 4
- **Date**: 2026-09-17
- **Verdict**: APPROVED
- **Findings**: 0 critical 1 warnings 3 observations

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | PASS |

## Findings

### F1 — Soft-fail init / root.update nadal poza commitem p2

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/tracing/init.py; src/ai_portfolio/web/app.py (working tree, nie w d5a3585)
- **Detail**: Commit p2 (`d5a3585`) soft-failuje start/exit child spanów w `spans.py`. Residual z Fazy 1 (impl-review F1 Fix A) — izolacja `get_client()` / `Langfuse()` oraz `root.update` na `/ask` — leży w niezacommitowanych zmianach (`init.py`, `web/app.py`, `tests/tracing/test_noop.py`). Sam `d5a3585` przy ustawionych kluczach i awarii SDK/init nadal może 500-ować `/ask`. Progress Fazy 2 jest `[x]`, ale hardening z triage F1 nie jest jeszcze w historii gita.
- **Fix A ⭐ Recommended**: Zacommitować hardening init/`root.update` (+ testy) zanim merge / przejście do Fazy 3.
  - Strength: Domknięcie decyzji z phase-1 review; spójna ścieżka no-op.
  - Tradeoff: Jeden commit poza „czystym” diffem p2.
  - Confidence: HIGH — zmiany już w working tree.
  - Blind spot: Nie odpalano żywego SDK z celowo złymi kluczami w tym przeglądzie.
- **Fix B**: Zostawić residual do osobnego follow-up przed Fazą 4 (demo z Langfuse).
  - Strength: Nie miesza p2 z triage p1.
  - Tradeoff: Okno ryzyka przy aktywnych kluczach pozostaje.
  - Confidence: MEDIUM — OK tylko lokalnie bez kluczy / z pewnymi kluczami.
  - Blind spot: CI nie łapie fail-fast Langfuse.
- **Decision**: Fixed via Fix A

### F2 — CallLog zapisuje nazwę przy wejściu w span, nie przy sukcesie

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Architecture
- **Location**: src/ai_portfolio/tracing/spans.py:100
- **Detail**: `record_span(name)` wywoływane przed body. Awaria `search()` / `complete()` i tak zostawia nazwę w CallLog. Zgodne z planem („aktywny span”), ale scorer `search_used` w Fazie 3 może policzyć przerwane wywołanie jako użycie.
- **Fix A ⭐ Recommended**: Udokumentować semantykę enter-based w planie Fazy 3 / komentarzu scorera.
  - Strength: Zero zmian w API; scorery wiedzą, co mierzą.
  - Tradeoff: `search_used` ≠ „search zakończony sukcesem”.
  - Confidence: HIGH — plan mówi „aktywny span”.
  - Blind spot: Brak datasetu z wymuszonym wyjątkiem mid-search.
- **Fix B**: Przenieść `record_span` na udane wyjście z body.
  - Strength: Semantyka „used = completed”.
  - Tradeoff: Drift względem obecnego brzmienia planu; early-empty nadal OK.
  - Confidence: MEDIUM — zależy od definicji FR-010 search_used.
  - Blind spot: Trzeba przejrzeć wszystkie ścieżki return w `answer_question`.
- **Decision**: Fixed via Fix A

### F3 — Pełne `question` w input child spanów Langfuse

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/cited_answer/service.py:54-58,64-67,86-89
- **Detail**: Spany `search_fts.gate` / `search` / `complete` przekazują pełne `question` jako `input`. Dla PoC/FR-011 OK; przy treściach klinicznych to PII w Langfuse. Output już ogranicza się do `hit_count` / `prose_len` (bez dumpa seedu) — zgodne z intencją planu.
- **Fix**: Zostawić na PoC; przy twardszej polityce danych skracać / hashować pytanie w metadata.
- **Decision**: ACCEPTED (PoC; hash/truncate question input under stricter data policy)

### F4 — Ręczny krok 2.4 (tree Langfuse) bez dowodu w diffie

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: N/A (Progress 2.4)
- **Detail**: Progress oznacza `- [x] 2.4` z sha `d5a3585`. Diff i testy CallLog potwierdzają nazwy/kolejność spanów lokalnie; ten przegląd nie weryfikował UI Langfuse. Możliwe „podpisanie na ślepo” albo potwierdzenie poza repo.
- **Fix**: Przy okazji kolejnego runu z kluczami zrobić screenshot / krótką notatkę w Notes zmiany.
- **Decision**: Fixed (Notes follow-up in change.md)
