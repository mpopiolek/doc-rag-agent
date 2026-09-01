<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Pierwsza odpowiedź z cytatem

- **Plan**: `context/changes/first-cited-answer/plan.md`
- **Scope**: Phase 3 of 3
- **Date**: 2026-09-01
- **Verdict**: APPROVED
- **Findings**: 0 critical 1 warning 2 observations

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

### F1 — Skan FR-008 traktuje prefiks `ADM.` jako zakotwiczony podciągiem

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — realny kompromis; zatrzymaj się, żeby to przemyśleć
- **Dimension**: Safety & Quality
- **Location**: `src/ai_portfolio/cited_answer/grounding.py:8-21`
- **Detail**: Plan wymaga podciągu: identyfikator z prozy, którego nie ma w złączonym `Hit.content`, → `empty`. Implementacja to spełnia (`field not in cited`). Skutek: `ADM.PRZYJECIE` w prozie przechodzi, gdy cytat ma `ADM.PRZYJECIE.SKIER_STATUS`. Regex łapie tylko wielkie `ADM.` — `adm.FAKE.POLE` omija skan. To jest słabość samego kontraktu „podciąg”, nie drift implementacji.
- **Fix A ⭐ Recommended**: Zostaw heurystykę i dopisz do planu, że FR-008 w S-01 to podciąg ASCII, nie token.
  - Strength: Kod, testy (`ADM.FAKE.POLE` vs `ADM.PRZYJECIE.SKIER_STATUS`) i treść fazy 3 już są zgodne.
  - Tradeoff: Krótszy prefiks pola albo inna wielkość liter nadal może ominąć odmowę.
  - Confidence: HIGH — plan wprost mówi o podciągu.
  - Blind spot: Nie sprawdzono żywego modelu, czy produkuje prefiksy zamiast pełnych identyfikatorów.
- **Fix B**: Porównywać zbiory pełnych tokenów (granica słowa / ten sam regex na cytatach i prozie).
  - Strength: Zamyka klasę „instrukcja krótszym `ADM.` niż w hicie”.
  - Tradeoff: Ścieżki menu z inną spacją wokół `->` mogą fałszywie odmawiać; trzeba dograć testy.
  - Confidence: MEDIUM — pełny token vs normalizacja ścieżek to dwa osobne brzegi.
  - Blind spot: Nie zmierzono, jak Completer formatuje ścieżki ` -> `.
- **Decision**: FIXED — via Fix A (addendum w plan.md; grounding.py bez zmian)

### F2 — Nie-int `start_char`/`end_char` daje 422 JSON, nie 400 HTML

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Dimension**: Safety & Quality
- **Location**: `src/ai_portfolio/web/app.py:96-106`
- **Detail**: Plan: 400/404 przy `SeedReadError` lub zakresie poza długością. Zakres poza końcem to 400 HTML (`Nieprawidłowy zakres`). FastAPI waliduje `int` wcześniej — `start_char=abc` to 422 JSON. HTMX nie wstawi overlayu. Linki z karty zawsze niosą inty.
- **Fix**: Zostaw 422 dla złośliwego query; cytaty z karty nie trafiają w tę ścieżkę.
- **Decision**: FIXED — zostawiamy 422 dla nie-int query; addendum w plan.md; handler bez zmian

### F3 — Overlay zawsze czyta `DEFAULT_SEED_DIR`, nie `seed_dir` z `create_app`

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Dimension**: Pattern Consistency
- **Location**: `src/ai_portfolio/web/app.py:104`
- **Detail**: `load_source_overlay` przyjmuje `seed_dir`, ale handler go nie podaje. Testy indeksują prawdziwy `data/seed`, więc GET `/source` i `indexed_db` są zsynchronizowane. Indeks z innego katalogu rozjechałby overlay z hitami.
- **Fix**: Przekazać `seed_dir` przez stan `create_app` tak jak `db_path`, gdy pojawi się fixture z tymczasowym seedem.
- **Decision**: FIXED — `create_app(..., seed_dir=)` + `load_source_overlay(..., seed_dir=state)`; test `test_overlay_uses_injected_seed_dir`

## Triage

- **Fixed:** F1 (Fix A), F2, F3
- **Skipped:** none
- **Accepted:** none
