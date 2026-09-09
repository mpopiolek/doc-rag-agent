<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: HITL note/flag — plan implementacji

- **Plan**: context/changes/hitl-note-flag/plan.md
- **Scope**: Phase 1 of 2
- **Date**: 2026-09-06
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

### F1 — Approve commits SQLite before the markdown log

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/hitl/store.py:130
- **Detail**: `approve()` UPDATEs waiting → approved, `commit()`s, then calls `append_approved()`. If mkdir/write fails, SQLite already has an approved row and `.md` has no matching block. The plan requires approve to be the single place that both promotes the row and appends Markdown; those two effects are not rolled back together. Fine for a one-user PoC until disk/permission failures show up.
- **Fix A ⭐ Recommended**: Call `append_approved()` before `conn.commit()` so a failed log write leaves the waiting row uncommitted.
  - Strength: Matches the plan's "approve is the only place that writes both"; one call site; tests already assert both artifacts.
  - Tradeoff: A crash after log write but before commit can leave an extra markdown block without an approved row (the opposite split).
  - Confidence: HIGH — current tests only cover the happy path; order is the missing invariant.
  - Blind spot: No test currently injects a failing log path.
- **Fix B**: Keep commit-first and document that SQLite is source of truth; treat the markdown file as best-effort CV evidence.
  - Strength: Avoids duplicate markdown on crash-after-append; matches "waiting is not a CV artifact".
  - Tradeoff: Demo log can silently lag the DB after I/O errors.
  - Confidence: MEDIUM — acceptable for PoC, weaker against the plan's dual side-effect wording.
  - Blind spot: Phase 2 UI will only show card success, not log-write failure.
- **Decision**: FIXED via Fix A

### F2 — Store exposes extra read helpers not in the plan

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Scope Discipline
- **Location**: src/ai_portfolio/hitl/store.py:68
- **Detail**: Plan operations were `request` / `approve` / `reject`. Implementation also has `waiting_count()` and `approved_rows()`, used by `tests/hitl/test_store.py`. They are not HTTP surface and do not violate "What We're NOT Doing". Harmless extras for domain tests.
- **Fix**: Leave them; they are the test/read surface for Phase 1 invariants.
- **Decision**: FIXED — left waiting_count/approved_rows as the Phase 1 test/read surface (no code change)

### F3 — Markdown log interpolates raw question and body

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/hitl/log.py:19
- **Detail**: `question` and `body` are written into markdown without flattening newlines. A body that contains `## ` can look like a second entry. Not SQL injection; not XSS on this path (plain file append). Plan did not require structured encoding.
- **Fix**: Flatten newlines in question/body before append, or keep as-is for PoC and do not render the log as HTML later.
- **Decision**: FIXED — flatten newlines in question/body before markdown append
