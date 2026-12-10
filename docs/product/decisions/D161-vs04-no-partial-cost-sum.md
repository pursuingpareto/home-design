# D161 — VS-04 a partial estimate shows no partial sum

**Status:** Confirmed  
**Date:** 2026-12-10  
**Scope:** What a partial estimate shows. Proposal 3 of [EST-002](../../implementation/tasks/EST-002.md) (§18), approved as recommended.  
**Amends:** [EST-001](../../implementation/tasks/EST-001.md)'s `priced_amount_minor` and the VS-01 panel's "Priced so far" (artifacts.md §8), when EST-002 is implemented.

## Decision

- The estimate payload no longer carries a "priced so far" sum, and the browser no longer shows one.
- A partial estimate shows each complete category's range, each line's ranges, and what is missing, but **no figure summed across an incomplete set**.

## Rationale

- [D136](D136-vs04-cost-by-category.md): "a partial subtotal is never shown as the cost." A homeowner could read "priced so far" as the cost of the frame and walls.

## Alternatives considered

- **"Priced so far" in the detailed view only,** labeled "not the cost": useful while filling in prices, but close to what D136 rules out.
- **Keep it in both views,** as in VS-01.
