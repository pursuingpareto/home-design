# D156 — No pytest-xdist yet: the checks run in parallel jobs and side-by-side processes

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Whether the backend tests take pytest-xdist as a dev dependency to run in parallel. Proposal 6 of [TEST-006](../../implementation/tasks/TEST-006.md) (§7, §11). Approved as recommended, with proposals 7 and 8 and routine items 1–5, by the product owner's choice in one reply.

## Decision

- **pytest-xdist is not added now.** The backend tests run in parallel through TEST-006's five CI jobs behind the `backend` gate (item 1) and, locally, through `scripts/check.sh` running the same groups as background processes, then the budgets alone (item 3). No new dependency.
- **Reconsidered when** the jobs other than the property sequences grow past them and a further split by files is not enough.

## Rationale

- After items 1–4 the slowest CI job is one property test, which no number of workers runs faster; xdist would not shorten CI.
- Locally it would save an estimated 1–3 minutes beyond the measured 19.6 (against 41.6 serial), for a new dependency, per-worker databases, and a conftest-wide change so Hypothesis's draws do not depend on which worker ran which tests (TEST-001 §8's determinism).

## Alternatives considered

- **xdist in CI's `backend-tests` and `backend-services` jobs and in `check.sh`**, with one database per worker, the budgets run alone, and the determinism fix.
- **xdist for local use only.**
