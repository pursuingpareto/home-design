# D154 — VS-04 real dead-load rows from public-domain sources now

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Where the real (not test) rows of VS-04's dead-load and density table come from, and when. Proposal 8 of [ANL-001](../../implementation/tasks/ANL-001.md) (§19), within [D133](D133-vs04-load-and-member-scope.md) (system-supplied dead loads from cited sources) and [D142](D142-vs04-inputs-for-reference-house-and-tests.md) (marked test tables in the tests). Decided as alternative (a), not the drafted recommendation.

## Decision

- **`ANL-001` fills the real dead-load table now with rows from public-domain sources,** each row cited (title, edition, table, page) with the date it was read. The named source for timber densities is the USDA Forest Products Laboratory's *Wood Handbook* (FPL-GTR-282, 2021), a U.S. government publication: eastern white pine and spruce-pine-fir, from its specific gravities (the moisture content stated).
- **Other materials and the roof and floor build-ups get a real row only where a public-domain source gives a value** the implementer can cite. A material or build-up without one has **no row**, and the members it loads say "Missing information: the weight of …" ([D075](D075-vs02b-declared-property-values.md): unknown is never 0). Test values never enter the real table; the test set stays separate (D142).
- **NDS specific gravities and ASCE 7-22's commentary dead loads are not used** for real rows until their publishers' terms allow it ([D132](D132-vs04-site-loads-and-design-value-sources.md)); the product owner may later supply sourced values for the remaining rows, recorded in a decision as D072's and D135's values are.
- A value the implementer cannot read in the source is left out, never estimated.

## Rationale

- Real content arrives where it can be sourced without a license, and the table's structure, citations, and gaps are exercised on real data before the NDS rows arrive.
- Leaving unsourced rows empty keeps D133's "cited source" and D075's "never 0" intact, and keeps test values out of real results.

## Consequences

- Real projects still read "Missing information" for every checked member until AWC permits the NDS design values (D132); the timber densities alone change no result.
- The data readiness list (`ALT-001`, D142) names the dead-load rows still missing.

## Alternatives considered

- **Ship the real table empty** and fill it with the product owner's sourced values together with the NDS rows (the drafted recommendation): no partial data, but nothing real in the table until then.
- **An owner-entered wall weight:** contradicts D129.
