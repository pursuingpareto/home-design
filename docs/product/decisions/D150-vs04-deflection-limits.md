# D150 — VS-04 deflection limits, creep, and the word for too much deflection

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** The deflection limits VS-04's checks apply, how long-term deflection is computed, and what result an excessive deflection gives. Proposal 4 of [ANL-001](../../implementation/tasks/ANL-001.md) (§19), within [D133](D133-vs04-load-and-member-scope.md) (deflection is checked) and [D134](D134-vs04-result-wording-and-detail-levels.md) (four words). Approved as recommended.

## Decision

- **The limits of IBC 2024 Table 1604.3, cited as commonly used limits, never as the code that applies** ([D130](D130-vs04-design-standards.md)):

  | Members | Under live load (L, Lr, or snow) | Total |
  |---|---|---|
  | Floor members | span / 360 | span / 240 |
  | Roof members (the "supporting nonplaster ceiling" row, since a ceiling may be added) | span / 240 | span / 180 |

- **Snow at 0.7 S** for deflection (the table's footnote j, which takes ASCE 7-22's strength-level snow to service level).
- **Total deflection includes creep** (NDS 2024 3.5.2): ΔT = Kcr · Δ_D + Δ_live, with Kcr 2.0 for Beams and Stringers and Posts and Timbers (timber is usually installed unseasoned) and 1.5 for Dimension lumber (seasoned).
- **A deflection over its limit makes the member "Over capacity"** (with D134's advice), and the detailed view names deflection as the governing check.
- The table's limits come from secondary knowledge until confirmed against IBC 2024's text, with ASCE 7-22's values (ANL-001 proposal 9).

## Rationale

- D133 asks for a deflection check, and neither ASCE 7 nor NDS sets limits; IBC Table 1604.3 is where they are commonly taken from, and footnote j already pairs it with ASCE 7-22's snow loads.
- The nonplaster-ceiling row is the stricter of the two that fit an exposed timber roof, so adding a ceiling later does not make a result optimistic.
- D134 fixed four words; an excessive deflection also calls for "a larger member or a professional's design".

## Alternatives considered

- **The "not supporting a ceiling" roof row** (span / 180 and span / 120): fits an exposed timber roof today, but understates where a ceiling is added.
- **Report deflection without judging it** (numbers in the detailed view only): borrows no limits, but D133 asks for a deflection check.
- **A fifth word for serviceability** ("Too springy"): clearer, but D134 fixed four words.
