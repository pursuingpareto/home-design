# D137 — VS-04 embodied carbon: A1–A3 from the carbon table, biogenic carbon never subtracted

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** What environmental estimate VS-04 produces, from which inputs, within which boundary. Proposal 5 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) (§11), revised for [D135](D135-vs04-system-supplied-prices-and-factors.md) and approved as recommended. The first output for D015 (environmental impact first-class).

## Decision

- **Embodied carbon only, product stage (A1–A3, cradle to gate).** The boundary is printed with every figure; transport, construction, use, and end of life (A4–C4) are named as not included.
- **Factors from the system's carbon table** (D135), each row with its source, date, and range, overridable by the owner:
  - keyed by **material** with a declared unit: `m3`, with volumes from the model (member and piece sections times reference-axis lengths, layer areas times thicknesses), or `kg` only when the table also gives the material's density;
  - keyed by **connection type** per `each` (steel plates and pegs have no modeled volume);
  - each row with a fossil factor (kgCO2e per unit) and, separately, a biogenic carbon content.
- **Biogenic carbon reported separately and never subtracted** from the A1–A3 total. The simple view shows, for example, "Embodied carbon: X–Y t CO2e (materials' manufacture)" and beside it "Carbon stored in straw and timber: Z t (not subtracted)".
- **A new artifact, `embodied_carbon`** (owner `estimating`), depending on the two schedules as the estimate does: lines per material and connection type, subtotals for the frame, the walls, and the connections, and totals gated as the estimate's (D136), with "Missing information" for missing factors. It carries the "Frame and walls only" label and its list of what is not included.
- **Two views,** as [D134](D134-vs04-result-wording-and-detail-levels.md) and [D136](D136-vs04-cost-by-category.md): the detailed view shows each line's quantity, factor, source, and date.
- **Not in VS-04:** operational energy, lifecycle cost, waste, and durability (FR-08). They need the whole envelope and climate data; the artifact names them as not computed.

## Rationale

- Volume-based factors per material match how environmental product data states them, and the model already knows every volume (Reference House 001 v3: 20.0 m³ of frame timber, 84.0 m³ of bales, 7.1 m³ of lime plaster, vs-04.md §1).
- Subtracting stored carbon would make a straw bale wall look carbon-negative, a contested claim that depends on end-of-life assumptions VS-04 does not model; reporting it beside the total shows it without deciding it (principle 3).
- A declared boundary, ranges, and sources meet FR-08's "transparent lifecycle boundaries and biogenic-carbon treatment".

## Alternatives considered

- **Factors keyed like the price lines** (per meter of a role and section): reuses the keys, but every published factor would need converting by hand.
- **One net figure** with biogenic carbon subtracted: one number to compare, but it settles a contested question silently.
- **Operational energy from the wall U-values:** walls are only part of the envelope and there is no climate data, so it would be invented precision.

## What this does not decide

Field names, payload shapes, and the table's file format (`ENV-001`); the values (the product owner, D135).
