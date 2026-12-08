# D122 — VS-03 the proposal list page's size case

**Status:** Confirmed; implemented ([TEST-004](../../implementation/tasks/TEST-004.md), VS-03, 2026-12-07)  
**Date:** 2026-12-07  
**Scope:** Which list page of proposals is size-gated, and at what ceiling, under vs-03.md routine item 15 ("D063's per-payload ceilings apply to proposal bodies"). Chosen as the recommendation of [TEST-004](../../implementation/tasks/TEST-004.md) §14 (item 10; measurements in §8.4).  
**Builds on:** [D063](D063-vs02-traceability-and-budgets.md) (canonical bytes; 256 KiB for the reference house, 2 MB for the largest supported case; the stop-and-report rule), [D090](D090-vs02b-budgets-and-named-wall-case.md) (a named case where no bound exists), [D105](D105-vs03-ai-size-bounds.md) (request text up to 2,000 characters), and [D113](D113-refuse-u0000-in-json-text.md) (which characters are allowed).

## Decision

- **The gated case is the true largest page:** 100 summaries (the list route's largest `limit`), each with a 2,000-character request of the costliest character allowed in canonical JSON, a control character such as U+0001, written as `\u0001` (6 bytes).
- It is gated at **2 MB** (2,000,000 canonical bytes), the largest-case ceiling. It measured **1,244,991 bytes (62%)**, so it is reported under D063's rule.
- **The plain-ASCII page of 100** (245,936 bytes, **94%** of 256 KiB) is **printed, not gated**.
- Each check prints its measurement.

## Rationale

- D105 bounds request text in characters, and a character takes 1 to 6 bytes in JSON, so a page's bytes vary about fivefold with what people type. Unlike walls (D090), the page has a true largest case: its count, each text's length, and the costliest character are all bounded. A ceiling on that case bounds every page the route can return.
- The 2 MB ceiling is D063's for the largest supported case, and this is one. Gating the plain-ASCII page at 256 KiB would be over half from the start and would still let the worst page through.

## Alternatives considered

- **Gate the plain-ASCII page at 256 KiB:** over half at once, and it does not bound the real page.
- **Gate only the default page of 50:** ignores `limit=100`.
- **A product change** (a byte bound on request text, or a smaller maximum `limit`): a task of its own, not a test task's.

## What this does not decide

- Records, previews, and candidate views, which TEST-004's routine item 6 gates at D063's ceilings.
- The time ceilings ([D121](D121-vs03-proposal-server-time-ceilings.md)).
- Any byte bound on request text.
