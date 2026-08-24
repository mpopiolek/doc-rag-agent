<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Kontrakt indeksu korpusu seed

- **Plan**: context/changes/seed-retrieval-contract/plan.md
- **Scope**: Phase 1–4 of 4
- **Date**: 2026-08-24
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical 2 warnings 2 observations

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | WARNING |
| Success Criteria | PASS |

## Findings

### F1 — Empty or typo seed dir can wipe the index

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/retrieval/indexer.py:99-111
- **Detail**: `index_seed` always `mkdir`s the seed directory, then prunes every `documents` row whose `source` is not on disk. An empty directory or a typo path that `mkdir` just created deletes the whole index. The lesson indexer returns early when there are no files, before prune. Intentional empty-dir prune (all seed files deleted) is a different, valid behavior.
- **Fix A ⭐ Recommended**: If `seed_dir` is missing, raise and do not create it; prune only when the directory already existed. Empty-but-real dir still prunes (user deleted files).
  - Strength: Stops the typo/`mkdir` wipe while keeping “files gone → drop docs”.
  - Tradeoff: CLI no longer silently creates a missing seed path.
  - Confidence: HIGH — `mkdir` is the unsafe part; tests already pass a real seed dir.
  - Blind spot: Have not checked whether anything relies on auto-creating `data/seed`.
- **Fix B**: Match the lesson: if `files` is empty, return without pruning.
  - Strength: Smallest patch; identical to `02_02_hybrid_rag/src/db/indexer.py`.
  - Tradeoff: Deleting every `.md` would leave stale documents in SQLite.
  - Confidence: MEDIUM — depends whether prune-on-empty is desired.
  - Blind spot: No test currently covers empty-dir prune vs skip.
- **Decision**: FIXED via Fix A

### F2 — `read()` I/O failures are not `SeedReadError`

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/retrieval/search.py:145-149
- **Detail**: Missing file raises `SeedReadError`. `UnicodeDecodeError` / `OSError` from `read_text` propagate raw, though `SeedReadError` is the planned read-failure type.
- **Fix**: Catch `OSError` and `UnicodeDecodeError` around `read_text` and re-raise as `SeedReadError`.
- **Decision**: FIXED

### F3 — `OpenAIEmbedder` accepts an explicit API key

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: src/ai_portfolio/retrieval/embeddings.py:32-38
- **Detail**: Plan said API key from the environment only. Production CLI uses `OpenAIEmbedder()` → `OPENAI_API_KEY`. The constructor still accepts `api_key=`, which is unused by the CLI and is not a hardcoded secret.
- **Fix**: Leave as DI for tests, or drop the parameter and read only `OPENAI_API_KEY`.
- **Decision**: FIXED — constructor reads only OPENAI_API_KEY

### F4 — Negative `read` offsets use Python slice wrap

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/ai_portfolio/retrieval/search.py:149
- **Detail**: `text[start_char:end_char]` with a negative start returns a suffix, not an invalid-range error. Callers from `search` hits use non-negative offsets.
- **Fix**: Reject `start_char < 0` (and optionally `end_char < start_char`) with `SeedReadError`.
- **Decision**: FIXED — reject start_char < 0 and end_char < start_char
