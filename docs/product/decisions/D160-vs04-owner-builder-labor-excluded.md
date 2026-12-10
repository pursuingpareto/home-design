# D160 — VS-04 owner-builders can exclude labor from the estimate

**Status:** Confirmed  
**Date:** 2026-12-10  
**Scope:** How an owner who builds the frame and walls themselves leaves their own labor out of the estimate. Proposal 2 of [EST-002](../../implementation/tasks/EST-002.md) (§18), approved as recommended.  
**Extends:** [D136](D136-vs04-cost-by-category.md), which lets the owner exclude an allowance with a reason; labor gains the same.

## Decision

- **One estimate-wide "labor excluded", with a reason** (for example "owner-builder: our own labor"), stored with the owner's overrides.
- Every line's labor then reads "excluded"; lines whose material price includes labor stay "included". The labor category is excluded with the reason, and the total can be complete on materials and allowances.
- **A per-line labor override still wins,** for a part the owner hires out (a framer for the joinery only).

## Rationale

- Many straw bale houses are owner-built; without this, an owner-builder's estimate overstates their cost by its largest part.
- Setting 0 on each of 16–21 lines is tedious, and a 0 reads as a price, not as "my own work".

## Alternatives considered

- **Per-line zero overrides only:** no new rule, but laborious and misleading in the detailed view.
- **No exclusion of labor:** the estimate always includes paid labor.
