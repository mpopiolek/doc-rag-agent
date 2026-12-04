---
change_id: offline-eval-trace
title: Offline eval trace
status: archived
created: 2026-09-09
updated: 2026-12-04
archived_at: 2026-12-04T12:34:16Z
---

## Notes

<!-- Free-form notes for this change: links, ad-hoc context, decisions that don't belong in research/frame/plan. -->

- **Langfuse UI (impl-review F4, 2026-12-04):** potwierdzone w UI — tree `ask` → `search_fts.gate` / `search` / `complete` (trace `70b0969e…`, ~2.77s, kind=cited). Screenshot w sesji review. (Output na screenie ma jeszcze pełne `prose` — sprzed triage F5; HEAD wysyła `prose_len`.)
- **Live eval (Progress 4.3, 2026-12-04):** `uv run ai-portfolio-eval --mode live` → 13/14 (FAIL: `cite-skier-ungrounded`). Case oznaczony `mock_only: true` — live pomija go; mock nadal stresuje grounding.
- **Addendum (impl-review full F1):** `.agents/skills/langfuse/` + `skills-lock.json` — skill pomocniczy, poza Changes Required; udokumentowany w plan.md.
