# D181 — VS-04 the data readiness list in the browser: a "What's missing" page

**Status:** Confirmed  
**Date:** 2026-12-15  
**Implemented:** [UI-007](../../implementation/tasks/UI-007.md) (2026-12-15).  
**Scope:** How the browser shows the data readiness list. Proposal 5 of [UI-007](../../implementation/tasks/UI-007.md) (§10, §18), approved as recommended.  
**Refines:** [D142](D142-vs04-inputs-for-reference-house-and-tests.md) and [D172](D172-vs04-data-readiness-route-and-fixture.md) (the data readiness route and its fixture), following [D174](D174-vs04-browser-layout-for-results.md)'s printable Details pages.

## Decision

- **A fourth Details page,** "What's missing", at `#/projects/<id>[/revisions/<rev>]/details/readiness`, printable, with **Print**.
- **Content, in the route's order:** the tables, each marked "Test values, not real data" when so; the site, set or not, and each lookup's status in words, never coordinates or values ([D131](D131-vs04-private-site.md)); the missing items grouped under Cost, Carbon, and Checks, as served, with Checks items saying "(n members)".
- **Nothing missing:** "Nothing is missing: every figure has a value.", adding "The tables hold test values, not real data." on test data.
- **Linked** from the Structure, Cost, and Carbon summaries when they are partial or have missing information, and from the Alternatives panel's footer.

## Rationale

- One list answers "why does my cost say Partial?" and can be handed to whoever supplies prices; a page of its own holds up to 52 items (ALT-001 §20) and prints cleanly, as the other Details pages do.

## Alternatives considered

- **A side-column panel:** always visible, but up to 52 items in a 400 px column.
- **Not in the browser in VS-04:** the route and fixture already meet AC4-12, but the owner has no single list.
