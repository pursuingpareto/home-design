# D151 — VS-04 unbalanced snow: the general load with W2 = 0.65

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** How VS-04's checks apply ASCE 7-22's unbalanced snow load on gable roofs, whose drift height needs the winter wind parameter W2. Proposal 5 of [ANL-001](../../implementation/tasks/ANL-001.md) (§19), within [D133](D133-vs04-load-and-member-scope.md) (balanced and unbalanced snow) and [D148](D148-vs04-conservative-snow-factors.md) (the snow factors). Approved as recommended.

## Decision

- **W2 = 0.65 for every site,** the top of ASCE 7-22's winter wind map range (0.25 to 0.65), stated as an assumption: "Assumes the windiest winter conditions the standard maps, for drifting snow."
- **The site lookup does not change:** SITE-001's adapter keeps discarding `winterWind` (analysis.md §2.11), and `SiteInputs` gains no field.
- **The general unbalanced load for every roof member,** where §7.6.1's slope range applies (on supported pitches, 3/12 to 7/12): windward 0.3 ps; leeward ps plus the drift surcharge hd γ / √S over 8 hd √S / 3 from the ridge, with hd = 1.5 √(pg^0.74 lu^0.7 W2^1.7 / γ), lu = W, and γ = 0.13 pg + 14 ≤ 30 pcf; also where W ≤ 20 ft. Wind from either side is checked.
- The equation, the slope range, and γ come from secondary sources until confirmed against ASCE 7-22's text (ANL-001 proposal 9).

## Rationale

- Conservative, and consistent with D148: the largest W2 can only overstate the drift.
- No change to SITE-001's implemented lookup, its stored results, or sites already set (D143 reuses found results, so a new field would be missing on them).
- The general load covers purlins and posts as well as rafters, without depending on a simplified rule whose survival in 7-22 is unconfirmed.

## Alternatives considered

- **Read W2 from the site:** most accurate, but a new adapter version and `SiteInputs` field, new stand-in rows, and earlier sites reading "Missing information" until set again.
- **Unbalanced snow "Not checked"** on 3/12–7/12 roofs: honest, but leaves those roofs' members unchecked.
- **ASCE 7-16's simplified rule for W ≤ 20 ft** (leeward pg on eave-to-ridge members, no W2): not confirmed in 7-22.

## Revisit

If real snow loads show W2's conservatism matters (a site's real W2 well below 0.65 on a low-pitch design), reading W2 from the site is a new adapter version and a decision of its own.
