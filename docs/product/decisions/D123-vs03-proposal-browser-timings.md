# D123 — VS-03 browser timings for proposals

**Status:** Confirmed; implemented ([TEST-004](../../implementation/tasks/TEST-004.md), VS-03, 2026-12-07)  
**Date:** 2026-12-07  
**Scope:** Which of UI-005's reported browser timings are gated. Chosen as the recommendation of [TEST-004](../../implementation/tasks/TEST-004.md) §14 (item 11; measurements in §4.2 and §8.5). UI-005 §13 reported them without gating them and left the ceilings to this task.  
**Builds on:** [D063](D063-vs02-traceability-and-budgets.md) (the browser ceilings of 10 s and 3 s, measured on the e2e dev-server setup; the stop-and-report rule), [D090](D090-vs02b-budgets-and-named-wall-case.md) (reusing those ceilings rather than adding numbers), and [D121](D121-vs03-proposal-server-time-ceilings.md) (the server's part, gated directly).

## Decision

For the 19-step scripted proposal "Remove every window", in Playwright against the e2e dev-server setup with the scripted engine:

- **Gated at D063's 10 s** (median of 5, no retries; stop and report above half): **Approve pressed until the head's views show the result.** It measured 3.7 s in CI (37%).
- **Printed, not gated:**
  - Send until the card shows (3.1 s in CI);
  - Send until its impact shows (6.0 s);
  - Send until its views show (8.7 s).
- No new ceiling is introduced. The browser ceilings describe the dev-server e2e setup, not a production build (D063).

## Rationale

- Approve until the head's views show is the wait a homeowner has after deciding. It fits D063's existing ceiling with room, so a render regression after approval fails CI.
- The Send timings add up three server calls of a 19-step proposal in sequence (create, preview, views), which D121 already gates on the server. Two of them are over half of 10 s, and Send until the views show is at 87%, so gating them would stop the implementation at once under D063's rule.

## Alternatives considered

- **Report all four,** as UI-005 did: nothing in the browser is gated.
- **Gate all four at 10 s:** two are over half at once.
- **Gate the Send timings on a new 1-step proposal case:** smaller numbers, at the cost of a new e2e case.

## What this does not decide

- The server's ceilings (D121).
- Product performance targets for users: none exist yet.
