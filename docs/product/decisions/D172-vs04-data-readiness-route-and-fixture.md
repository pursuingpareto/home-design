# D172 — VS-04 the data readiness list: a route, and a pinned list for the reference house

**Status:** Confirmed  
**Date:** 2026-12-14  
**Scope:** What the data readiness list is, and where it lives. Proposal 4 of [ALT-001](../../implementation/tasks/ALT-001.md) (§17), approved as recommended.  
**Refines:** [D142](D142-vs04-inputs-for-reference-house-and-tests.md) ("a data readiness list reports which of the reference house's lines and checks still lack real values") and AC4-12.

## Decision

- **A route per project and revision** (`GET …/data-readiness`, the head by default) lists what the revision's figures still lack, from what the artifacts already name: the estimate's `missing` list, the carbon artifact's `missing` list, and the checks' "Missing information" texts, each with how many members it affects. It also says which tables (prices, carbon, design values, dead loads) hold test values, and whether a site is set with its lookup results' status (never coordinates or values).
- **The owner's overrides count as values:** the list is what nobody has supplied.
- **A pinned fixture** holds the list for a new Reference House 001 on the real tables, with no books and no site; a change to what is missing shows as a reviewed diff in the repository.

## Rationale

- One route serves both the homeowner (what their project still needs) and the product owner (what the real tables lack), and the fixture lets the product owner read the reference house's gaps in the repository without running the application.

## Alternatives considered

- **The route only:** the product owner runs a new project against the real tables to see the list.
- **A generated document under `docs/`,** checked for drift in CI: easy to read, but it ties the docs check to the backend.
- **Overrides counted as missing too:** answers "what is left to source" more literally, but a homeowner's complete estimate would still show a long list.
