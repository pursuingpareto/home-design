# D106 — VS-03 `AI-001` merges on its own

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** How `AI-001` reaches `main`. Chosen as the recommendation of [AI-001](../../implementation/tasks/AI-001.md) §13 (proposal 5).  
**Amends:** [vs-03.md](../../implementation/acceptance-tests/vs-03.md) §19 (`API-002` "merges with AI-001 if either alone would leave `main` with an unused module or an empty route").

## Decision

- **`AI-001` merges on its own,** after its pull request's CI passes, as [MODEL-007](../../implementation/tasks/MODEL-007.md) did ([D099](D099-vs03-proposal-step-source.md)).
- Until `API-002` wires it into the application, the `ai` module is used only by its tests and the developer runner (AI-001 §9.3). The roadmap's limitations say so.
- `API-002` merges on its own too, after AI-001; it must not leave an empty route.

## Rationale

- The module and its tests are reviewed and CI-checked on their own, and `API-002` is drafted against real code.
- The runner makes the module usable, with the scripted engine or a live key ([D103](D103-vs03-live-key-in-development.md)), before the routes exist.

## Alternatives considered

- **Following §19 as written:** `AI-001` waits on a branch and `API-002` is built on top and merged with it, as MODEL-006 merged with ASM-001. `main` never has an unused module, but AI-001 reaches `main` only after `API-002` is drafted and implemented.
