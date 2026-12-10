# D164 — VS-04 real prices from cited public sources now; labor waits for quotes

**Status:** Confirmed  
**Date:** 2026-12-10  
**Scope:** What the real price table holds before the product owner supplies quotes. Proposal 6 of [EST-002](../../implementation/tasks/EST-002.md) (§18), approved as revised.  
**Refines:** [D135](D135-vs04-system-supplied-prices-and-factors.md) ("the product owner supplies the values") and [D142](D142-vs04-inputs-for-reference-house-and-tests.md), as [D154](D154-vs04-dead-loads-from-public-sources.md) did for dead loads.

## Product owner direction

"I would love to have estimates of prices wherever possible but I don't want to mislead users."

## Decision

- **Material rows from posted supplier prices:** `EST-002`'s implementation researches prices that sawmills, bale suppliers, and plaster and other material suppliers publish, for the template's keys. Each row's range spans the prices found, with every source (supplier, page, date read) and its region cited. Conversions are exact where they can be (a price per board foot to a price per meter of a nominal section); any assumption a conversion needs (for example a bale's size, to price a square meter of wall) comes from a cited source and is stated in the row.
- **A contingency row from a U.S. federal estimating guide** (the VA's or GSA's), read in full and cited by edition and page, with the note that it is public-building practice applied to a preliminary home estimate.
- **Labor stays "Missing information"** until the product owner supplies quotes (D135): no public source gives labor per joint or per square meter of wall, and a wage times an assumed productivity would be invented. **Allowances** get a row only where a public source supports one.
- **A key with no source found has no row,** never an estimate and never a test value. Prices are retail as posted, dated, and region-named, and the detailed view shows each source and date ([D136](D136-vs04-cost-by-category.md)); the owner's own prices replace them.
- Each later set of values the product owner supplies is recorded in a decision, as D072's was.

## Rationale

- Real, cited, dated ranges are estimates a homeowner can rely on as far as they go; a figure with no source is the kind that misleads.
- Labor is where no public source exists, so it alone waits for the product owner's quotes; meanwhile owner-builders can exclude it ([D160](D160-vs04-owner-builder-labor-excluded.md)) and others can enter their own.

## Alternatives considered

- **Materials only, no contingency:** avoids applying public-building practice to homes, but leaves every total gated on contingency.
- **An empty real table until the product owner supplies values** (the draft's recommendation): strictest, but no real estimate at all until then.
- **Labor from wages times an assumed productivity:** the productivity would be invented, contrary to D135.
