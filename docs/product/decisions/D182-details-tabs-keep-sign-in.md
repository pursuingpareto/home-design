# D182 — Details tabs keep the sign-in (`rel="opener"` for the app's own pages)

**Status:** Confirmed  
**Date:** 2026-12-15  
**Implemented:** [UI-006](../../implementation/tasks/UI-006.md) (2026-12-14, its §21 reading 1) for the existing Details links; [UI-007](../../implementation/tasks/UI-007.md) (2026-12-15) for the new ones.  
**Scope:** How the browser opens its own Details pages in a new tab. Proposal 6 of [UI-007](../../implementation/tasks/UI-007.md) (§13, §18), approved as recommended; settles UI-006 §21 reading 1.  
**Refines:** [D174](D174-vs04-browser-layout-for-results.md) (Details pages opened in new tabs) and [D050](D050-vs01-authentication-authorization.md) (the sign-in, held in `sessionStorage`). Replaces UI-006 §12's `rel="noopener"` wording.

## Decision

- **The app's own Details pages** (checks, cost, carbon, an alternative's pages, and What's missing) open in a new tab with `target="_blank"` and `rel="opener"`, so the new tab inherits the session's sign-in and does not ask for it again.
- **Any link that leaves the app** uses `rel="noopener noreferrer"`. The Details pages have none today; sources are shown as text.

## Rationale

- A `noopener` tab starts with empty session storage, so each Details tab would ask the owner to sign in again. The pages are same-origin and the app's own, so `noopener`'s protection against a foreign page opened from ours does not apply.

## Alternatives considered

- **`noopener` and sign in again in each Details tab:** as UI-006 §12 first wrote, at a sign-in per tab.
- **Details in the same tab:** no question of the session, but going back reloads the workspace or the comparison, which takes seconds.
