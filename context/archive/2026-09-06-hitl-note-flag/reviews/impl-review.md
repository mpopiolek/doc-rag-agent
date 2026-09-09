<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: HITL note/flag — plan implementacji

- **Plan**: context/changes/hitl-note-flag/plan.md
- **Scope**: Phase 1 of 2 and Phase 2 of 2 (full plan)
- **Date**: 2026-09-09
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical 3 warnings 2 observations

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | WARNING |
| Scope Discipline | PASS |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | WARNING |
| Success Criteria | PASS |

## Findings

### F1 — Note prefill is question plus sources, not question only

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Plan Adherence
- **Location**: src/ai_portfolio/web/app.py:68
- **Detail**: Plan Phase 2: note textarea initial value is the `/ask` question. `_note_prefill()` appends a "Źródła:" list of hit ranges; `tests/web/test_ask.py` asserts that string. Refusal stays flag-only (`allow_note=false`), so the drift is on the cited card only. Functionally useful for the CV log, but it is not the written contract.
- **Fix A ⭐ Recommended**: Document the richer prefill as a plan addendum (question + cited sources) and keep the code.
  - Strength: Matches what tests and README already describe (editable note after a cited card); sources in the note body make `.data/hitl-log.md` more useful as CV evidence.
  - Tradeoff: Plan becomes slightly post-hoc on this one sentence.
  - Confidence: HIGH — behavior is deliberate (helper + test), not an accident.
  - Blind spot: Stakeholders who approved "prefill = question" were not re-asked.
- **Fix B**: Revert prefill to `question.strip()` only; drop the "Źródła:" assertion.
  - Strength: Restores the Phase 2 contract literally.
  - Tradeoff: Analyst must re-type source location into the note; log entries get thinner.
  - Confidence: HIGH — one helper and one test assertion.
  - Blind spot: `question.html` `data-prefill` / `afterSwap` still needed if the textarea is swapped by HTMX.
- **Decision**: FIXED via Fix A — plan addendum 2026-09-09; `_note_prefill` unchanged

### F2 — Approve/log I/O failures become HTTP 500, not panel HTML

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/web/app.py:294
- **Detail**: HITL routes catch `HitlValidationError`, `HitlPendingNotFound`, and `ValueError` only. `sqlite3.Error` and `OSError` from `HitlStore.approve` / `append_approved` propagate. `/ask` maps Completer failure to `completer_failed.html`; a disk/SQLite failure on approve leaves HTMX with a 500 instead of an idle panel. Plan required 200+idle only for empty-note validation, not for store I/O. One-user PoC until `.data/` is unwritable.
- **Fix A ⭐ Recommended**: Catch store I/O in the web layer (or wrap in a `HitlError`) and return `hitl_panel(..., hitl_state="idle", hitl_error=...)` with 200.
  - Strength: Same HTMX contract as empty-note validation; panel stays on the card.
  - Tradeoff: Hides the real exception from the HTTP status; need a short, non-leaky message.
  - Confidence: HIGH — Completer already uses this pattern on `/ask`.
  - Blind spot: No test currently injects a failing log path or locked DB.
- **Fix B**: Leave 500s; document that SQLite/markdown I/O is operator-visible, not in-card.
  - Strength: Failures stay loud in uvicorn logs; no extra error taxonomy.
  - Tradeoff: Broken approve swap on a cited/refuse card.
  - Confidence: MEDIUM — acceptable for localhost PoC, weaker vs HTMX panel UX.
  - Blind spot: Access logs still include `?token=` (existing, not unique to HITL).
- **Decision**: FIXED via Fix A — catch OSError/sqlite3.Error on HITL routes; 200 idle panel

### F3 — Approve error path drops question, hits, and allow_note

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: src/ai_portfolio/web/app.py:300
- **Detail**: `hitl_reject` rebuilds the panel from form `question`, citation lists, and `allow_note`. `hitl_approve` on missing/invalid `pending_id` calls `hitl_panel` with only `hitl_error`. Default `allow_note` then becomes `bool(hits)` → false, so a cited card can lose **Zapisz notatkę** after a stale approve. Happy-path approve returning a bare `approved` state is fine (plan: message on the card, no inbox).
- **Fix**: Parse the same form fields as `hitl_reject` and pass `question`, `hits`, and `allow_note` into the approve error panel.
- **Decision**: FIXED — approve error panel gets question, hits, allow_note like reject

### F4 — Extra HITL template and question.html chrome

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Scope Discipline
- **Location**: src/ai_portfolio/web/templates/hitl_panel.html:1
- **Detail**: Plan named `answer_card.html` and `refuse.html` only. Implementation splits the panel into `hitl_panel.html` (included by both cards) and adds `#hitl-note-body` CSS plus `htmx:afterSwap` prefill copy in `question.html`. Panel still lives in `#answer`, outside `#ask-form`. Not a "What We're NOT Doing" breach. Phase 1 extras `waiting_count` / `approved_rows` remain test-only (already triaged).
- **Fix**: Leave the split; it is how both cards share `#hitl-panel` without duplicating HTMX.
- **Decision**: FIXED — left hitl_panel.html split and question.html chrome (no code change)

### F5 — Every HitlValidationError is treated as empty note body

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: src/ai_portfolio/web/app.py:275
- **Detail**: The validation handler always sets `allow_note=True` and copy "Treść notatki nie może być pusta." A refuse-card `kind=note` POST (button hidden; route still accepts it) would show a note textarea. A failed `lastrowid` in the store would reuse the same copy. Happy-path tests cover empty body on a cited card only.
- **Fix**: Pass through parsed `allow_note`; optionally reject `kind=note` when `allow_note` is false so the refuse invariant is server-side.
- **Decision**: FIXED — refuse `kind=note` rejected server-side; validation keeps parsed `allow_note`

## Triage

- **Fixed**: F1 (Fix A), F2 (Fix A), F3, F4 (left split), F5
- **Date**: 2026-09-09

