# D121 — VS-03 server-time ceilings for a proposal

**Status:** Confirmed; implemented ([TEST-004](../../implementation/tasks/TEST-004.md), VS-03, 2026-12-07)  
**Date:** 2026-12-07  
**Scope:** The time ceilings for the server's part of a proposal, which vs-03.md routine item 15 asks for ("set from measurements in D063's form, with its stop-and-report rule"). Chosen as the recommendation of [TEST-004](../../implementation/tasks/TEST-004.md) §14 (item 9; measurements in §8.1–§8.2).  
**Builds on:** [D063](D063-vs02-traceability-and-budgets.md) (the form and the stop-and-report rule), [D090](D090-vs02b-budgets-and-named-wall-case.md) (reported, not gated, checks), [D092](D092-vs03-applying-a-proposal.md) (at most 20 steps), [D095](D095-vs03-ai-engine.md) (the 60 s deadline), and [D097](D097-vs03-invalid-partial-unsupported.md) (up to 2 repairs).

## Decision

On Reference House 001 v3, in-process with the in-memory store, a 20-step proposal (the most D092 allows). Each check is the median of 5 runs, gated in CI, with no retries:

| Check | Ceiling |
|---|---|
| Create the proposal (the server's part, with the scripted engine) | 10 s |
| Preview `ApplyProposal` | 10 s |
| The candidate views | 10 s |
| Commit `ApplyProposal`, with all five artifacts derived | 10 s |

- **The worst create** (20 steps whose last step is out of range in all three attempts, so the outcome is `invalid`) is **printed, not gated** (`reported, not gated`).
- Each check prints its measurement. **If a CI measurement exceeds half its ceiling, the implementation stops and reports to the product owner rather than raising the ceiling** (D063).
- These are regression ceilings for the in-process service, not user-facing targets, as D063's are.

## Measured (TEST-004 §8.1, local; CI is about 1.6–1.9× slower)

- **20 steps:** create 1,728 ms, preview 1,813 ms, views 1,787 ms, commit 1,867 ms. That is about 2.8–3.5 s in CI, or 30–35% of 10 s.
- **The worst create:** 4,921 ms, about 7.9–9.4 s in CI.

## Rationale

- **10 s:** a 20-step proposal runs about 20 reference-house edits, each about as costly as a single preview, whose ceiling is 1 s (D063). 10 s keeps D063's headroom of several times the CI measurements. Shared runners vary by several times, and the gates have no retries.
- **The worst create is reported:** it does three times the work, and the 60 s deadline already bounds it in production (D095). A 10 s gate would sit at its CI measurement, and a separate ceiling would add a number with less headroom than D063 asks for.

## Alternatives considered

- **5 s ceilings** (D063's large-case number): no new number, but CI would measure about 55–70% and stop at once under D063's rule.
- **Gate the 19-step scripted proposal ("Remove every window")** instead of a 20-step test row: no test-only script, but not the largest proposal D092 allows.
- **Gate the worst create at 20 s.**

## What this does not decide

- Proposals on large houses (TEST-004 item 13).
- The size ceilings for proposal bodies (TEST-004 items 6 and 10).
- The browser timings (TEST-004 item 11).
- Any product performance target.
