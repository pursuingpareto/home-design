# D135 — VS-04 prices and carbon factors: system-supplied regional tables, with owner overrides

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Who supplies the prices and environmental factors that VS-04's estimates use. Sub-question 6 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) §8.6, extending [D129](D129-vs04-system-estimated-loads-and-member-strength.md)'s layperson direction to cost and carbon. Approved as recommended.  
**Resolves in part:** open question 6, for the form of price and environmental data (product-maintained tables with sources); the values and any licensed source stay with the product owner.  
**Amends:** the draft's proposals 4, 5, and 10 and routine item 13, which had the owner fill in every price and factor.

## Decision

- **The system supplies defaults** from two product-maintained regional tables, one of prices and one of carbon factors. Like D132's design-value table, they are versioned and kept in the repository, and every row has its source, date, region, and a low–high range.
- **The product owner supplies the values,** from sources that can be cited: for example, quotes from Vermont timber framers and straw bale builders, or published cost and environmental data the product is licensed to use. A set of values is recorded as D072's design intent was.
- **A project uses the current tables by default,** and every estimate names the table versions it used (principle 6).
- **Owner overrides:** a row in the project's own price book (for example, a real quote) replaces the table's row for that project, and the detailed view marks it "your price". The same holds for carbon factors.
- **Gaps stay honest:** a line with neither a table row nor an override shows "Missing information" (D134's words), never 0 and never a guess.
- **Until the product owner supplies values,** tests use plainly marked test values, and real projects show "Missing information" (D132's pattern).
- **Importing from a licensed dataset later** (a commercial cost dataset, or an environmental source such as the ICE database or EC3) is possible through the same tables, after its terms are checked (open question 6).

## Rationale

- A layperson cannot price joinery or name a carbon factor any more than choose a design load (D129).
- General construction cost datasets are licensed products and likely cover pegged joinery and straw bale walls poorly, the product's specialty lines; tables built from cited regional sources can cover exactly those.
- Ranges and sources on every row meet FR-08's "ranges, confidence/provenance" without invented precision.

## Alternatives considered

- **Owner-filled books only** (the draft): no data to maintain, but cost and carbon stay empty for a layperson until a builder fills them in.
- **A licensed commercial dataset as the default:** broad coverage at once, but at a cost, and likely weak on timber frame and straw bale.
- **The builder fills in prices** through VS-06's collaboration: realistic for the last mile, but it does not help before a builder is involved.

## What this does not decide

The cost categories, labor, allowances, contingency, and how ranges add up (proposal 4); the carbon boundary, factor units, and biogenic carbon (proposal 5); what Reference House 001 and the tests use (proposal 10).
