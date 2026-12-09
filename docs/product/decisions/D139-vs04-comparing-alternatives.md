# D139 — VS-04 comparing alternatives side by side

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** What a comparison of alternatives shows, and when it may call one "lowest". Proposal 7 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) (§13), revised for [D134](D134-vs04-result-wording-and-detail-levels.md)–[D138](D138-vs04-alternatives-as-change-sets.md) and approved as recommended. D016's "side-by-side alternatives first".

## Decision

- **Columns:** the current design and up to three alternatives (D138).
- **Rows, in the simple view:**
  - **cost,** frame and walls only: a low–high range, or "partial" with what is missing (D136);
  - **embodied carbon:** a range, with the stored carbon beside it and not subtracted (D137);
  - **structure:** counts in D134's words (within estimated loads, over capacity, not checked, missing information);
  - **walls' heat loss:** the area-weighted U-value, when the layer values are known (D071);
  - **key quantities:** frame timber volume, net wall area, and connections by type;
  - **what changes** against the current design: counts, as the confirmation dialog shows them.
- **The detailed view** opens any cell to its lines and sources (D134).
- **Derived on request, not stored,** as D094's candidate views: each column's artifacts come from its candidate, the current tables, overrides, and site values. All five derive in 24–31 ms on Reference House 001 v3 and 147–188 ms on D090's named wall case (vs-04.md §1).
- **The same figures as the revision:** an alternative's figures equal those of the revision that choosing it produces (D041). This is a tested invariant.
- **"Lowest" only when it is true:** a column is marked lowest cost or lowest carbon only when every column's figure is complete and, for ranges, its high is below every other column's low; otherwise the comparison says "ranges overlap" or "missing information".
- **"Over capacity" stands out:** a column with any member over capacity is flagged, and is never marked lowest cost without that flag beside it.
- **No "balanced" label:** no document defines it; goals (proposal 9) show how each column stands against the user's targets.
- **Views:** any column can be shown in 2D and 3D through D117's Before / After switch.

## Rationale

- A homeowner decides on totals, so the simple view shows them, with structure in the same words as the checks panel.
- "Lowest" claims only when complete and non-overlapping, and the over-capacity flag, keep a cheaper but undersized or under-priced option from looking like the winner (principle 3, FR-09's "validate ... before asserting savings").
- Derivation is cheap, so storing comparisons would keep payloads that can be derived again in milliseconds.

## Alternatives considered

- **Stored comparisons:** reproducible records, at the cost of storing derivable payloads.
- **A weighted score** that ranks columns: needs weights, which is D016's interactive optimization, later.
- **Differences only:** compact, but the totals being decided on are hidden.

## What this does not decide

Routes, payload shapes, and layout (`ALT-001`, `UI-007`); the AI's part (proposal 8); goals (proposal 9).
