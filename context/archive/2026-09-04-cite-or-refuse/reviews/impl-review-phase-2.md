<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Cite or refuse — plan implementacji

- **Plan**: context/changes/cite-or-refuse/plan.md
- **Scope**: Phase 2 of 2
- **Date**: 2026-09-06
- **Verdict**: REJECTED
- **Findings**: 1 critical 1 warning 1 observation

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | FAIL |
| Scope Discipline | PASS |
| Safety & Quality | PASS |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | FAIL |

## Findings

### F1 — Kontrakt HTML karty FR-009 nie jest w testach `/ask`

- **Severity**: ❌ CRITICAL
- **Impact**: 🏃 LOW — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Dimension**: Plan Adherence
- **Location**: tests/web/test_ask.py:91
- **Detail**: Faza 2 wymaga, by `NONSENSE_QUESTION` asertował `article` z `class="answer-card"` i `data-answer-kind="empty"`, copy `nie wiem`, brak `cited`, brak `.citations` / `citation-link` / `data-source`, Completer nie wołany. `test_nonsense_refuses_without_completer` nadal sprawdza tylko kind `empty`, `nie wiem` i `completer.calls == []`. `test_invented_field_ask_is_refusal_html` w `tests/web/test_source.py:144` ma stare asercje (200, empty, FAKE_FIELD, nie wiem) bez chrome karty. Git: po `b955bbd` (faza 1) brak diffa testów. Szablon `refuse.html` już ma kartę, więc dodane asercje powinny przejść.
- **Fix**: Dopisać zaplanowane asercje HTML w teście nonsensu i w `test_invented_field_ask_is_refusal_html` (answer-card, brak listy cytatów).
- **Decision**: FIXED

### F2 — Kryterium 2.5 nie jest zakodowane; Progress fazy 2 nadal otwarty

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Dimension**: Success Criteria
- **Location**: tests/web/test_ask.py:61
- **Detail**: Plan: `test_empty_question_is_200_without_completer`, `test_missing_index_is_not_refusal` i `test_completer_error_is_not_refusal` mają asertować brak `class="answer-card"`. Żaden z trzech tego nie robi. Progress 2.1 / 2.2 / 2.5 / 2.3 / 2.4 zostaje `[ ]` (nie ma ślepego podpisu). `uv run pytest tests/web/test_ask.py tests/web/test_source.py tests/cited_answer -q` → 26 passed; `uv run pytest -q` → 50 passed. Suite jest zielony bez zamknięcia kontraktu fazy 2. Szablony empty/index/completer-failed to nadal gołe `<p>` (faza 1), więc asercje 2.5 też powinny przejść po dodaniu.
- **Fix**: Dodać `assert 'class="answer-card"' not in response.text` w trzech testach stanów nie-FR-009; potem zaznaczyć 2.1 / 2.2 / 2.5 po commicie.
- **Decision**: FIXED

### F3 — Test błędu Completera nie asertuje kindu

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Dimension**: Pattern Consistency
- **Location**: tests/web/test_ask.py:122
- **Detail**: Plan każe zachować Completer error ≠ „nie wiem” i dodać brak `answer-card`. `test_missing_index_is_not_refusal` sprawdza `data-answer-kind="index-unavailable"` i brak `empty`. `test_completer_error_is_not_refusal` sprawdza copy i brak `nie wiem`, bez `data-answer-kind="completer-failed"` i bez braku `empty`. Poza zakresem fazy 2 poza brakiem `answer-card`.
- **Fix**: W tym samym teście dodać `data-answer-kind="completer-failed"`, brak `empty` oraz brak `class="answer-card"` (z F2).
- **Decision**: FIXED
