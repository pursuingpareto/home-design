# D167 — VS-04 the owner's carbon overrides in a carbon book of their own

**Status:** Confirmed  
**Date:** 2026-12-10  
**Scope:** Where the owner's carbon-factor overrides live. Proposal 3 of [ENV-001](../../implementation/tasks/ENV-001.md) (§17), approved as recommended.  
**Refines:** [D135](D135-vs04-system-supplied-prices-and-factors.md) ("the same holds for carbon factors").

## Decision

- **A carbon book, kept like the price book and separate from it:** a new table `carbon_books` (migration `0008_carbon_books`), append-only versions per project with a stable `carbon_book_id`; `PUT`/`GET /api/v1/projects/{id}/carbon-book`, owner-only; not a command, no revision.
- `embodied_carbon`'s fingerprint holds the carbon book's identity; a carbon book version stales only `embodied_carbon`, and a price book version only the estimate.

## Rationale

- Exact staleness: a new price does not re-derive the carbon, nor a new factor the cost, and each editor saves its own book.

## Alternatives considered

- **A carbon section in the price book** (`format` 3): no migration or routes, but every change to either stales both artifacts, and the price-book form must carry the section.
- **No carbon overrides in VS-04:** contrary to D135 and AC4-05.
