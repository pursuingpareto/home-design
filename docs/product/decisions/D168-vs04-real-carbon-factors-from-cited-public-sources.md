# D168 — VS-04 real carbon factors from cited public sources now; no licensed datasets

**Status:** Confirmed  
**Date:** 2026-12-10  
**Scope:** What the real carbon table holds before the product owner supplies values, and which sources may be used. Proposal 4 of [ENV-001](../../implementation/tasks/ENV-001.md) (§17), approved as recommended.  
**Refines:** [D135](D135-vs04-system-supplied-prices-and-factors.md) and [D142](D142-vs04-inputs-for-reference-house-and-tests.md), as [D154](D154-vs04-dead-loads-from-public-sources.md) did for dead loads and [D164](D164-vs04-real-prices-from-cited-public-sources.md) for prices.

## Decision

- **`ENV-001`'s implementation fills the real carbon table now** with values from:
  - **U.S. government publications** (public domain), for example the USDA Forest Products Laboratory's *Wood Handbook* (densities) and USDA Forest Service work on wood's carbon fraction;
  - **individual values from published EPDs and peer-reviewed studies,** each cited by document, table or page, and date read: a value cited as a fact, the document not reproduced.
- Each row's range spans the values found; each source's region is stated (a non-U.S. source named as such). Stored carbon for wood and straw may be computed as density × carbon fraction × 44/12, with every input cited and the arithmetic stated in the row's `basis`.
- **Not used:** ICE (needs a Tools and Integration licence), EC3 (a paid licence; no redistribution), and the Carbon Leadership Forum's baselines as a dataset (share-alike), unless the product owner decides otherwise in a later decision.
- **A material or connection type with no such value has no row:** "Missing information", never an estimate and never a test value. The implementation notes list what was found and what was not, for the data readiness list and the product owner.

## Rationale

- The product owner's direction for prices ("estimates wherever possible, without misleading", D164) applies to carbon: real, cited, dated values as far as they go, and honest gaps.
- The broad datasets' terms do not allow their values in this product's repository without a licence or a share-alike licence on the table.

## Alternatives considered

- **Ship the real table empty** until the product owner supplies values: strictest, but no real carbon at all.
- **CLF's baselines under CC BY-SA 4.0:** broad North American averages, but share-alike on part of the repository and no straw, clay, or lime.
- **License ICE:** broad, natural materials included, at a cost and on terms not yet seen.
