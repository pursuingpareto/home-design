# D158 — The budgets stay on every pull request, in their own job

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Whether the size and time budgets ([D063](D063-vs02-traceability-and-budgets.md), [D090](D090-vs02b-budgets-and-named-wall-case.md), [D121](D121-vs03-proposal-server-time-ceilings.md)–[D125](D125-vs03-proposals-on-large-houses.md)) move off the per-pull-request path. Proposal 8 of [TEST-006](../../implementation/tasks/TEST-006.md) (§9, §11). Approved as recommended, with proposals 6 and 7 and routine items 1–5, by the product owner's choice in one reply.

## Decision

- **Every budget test, gated and reported, runs on every code pull request**, in its own CI job (`backend-budgets`, TEST-006 item 1) and, in `scripts/check.sh`, alone after the other groups (item 3). D063's rules are unchanged: medians of 5, no retries, and a CI measurement above half its ceiling is reported to the product owner.

## Rationale

- After the split, CI does not wait for the budgets, so moving them would save no wall time.
- A time regression is found on the pull request that causes it, not after its merge.
- Alone, on a fresh runner with no Postgres container beside them, the measurements are cleaner (locally they took 4.3 min alone against 7.8 min inside the full run, on the same code).

## Alternatives considered

- **Move only the five reported-only tests** (D125's large houses, D121's worst create, D090's named wall case's commit and preview; 3.8 min of the full local run) to a scheduled or manual run, leaving every gate on pull requests.
- **Move all of them to a scheduled run**, which would change D063.
