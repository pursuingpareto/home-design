# D148 — VS-04 snow factors: the most conservative values for a heated house

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** The exposure, thermal, and slope factors VS-04's checks use to turn the site's ground snow load into a roof snow load, when the owner says nothing about the site's exposure or the roof. Proposal 2 of [ANL-001](../../implementation/tasks/ANL-001.md) (§19), within [D129](D129-vs04-system-estimated-loads-and-member-strength.md) (the owner specifies no loads) and [D133](D133-vs04-load-and-member-scope.md) (balanced and unbalanced snow from the ground snow load). Approved as recommended.

## Decision

- **Ce = 1.2:** a sheltered site in Surface Roughness B (ASCE 7-22 Table 7.3-1), the largest value for a building that is not above the tree line.
- **Ct = 1.2:** the top of Table 7.3-3 for heated structures with unventilated roofs (about R-50 and above), which a straw bale house's roof plausibly reaches.
- **Cs from the Ct ≥ 1.2 curve** for surfaces that are not unobstructed and slippery (Figure 7.4-1): 1.0 for every supported pitch (3/12 to 12/12, at most 45°).
- So the sloped-roof snow load is **ps = 0.7 × 1.2 × 1.2 × 1.0 × pg = 1.008 pg**.
- **Stated as an assumption** in every result's detailed view: "Assumes a sheltered site and a well-insulated roof that holds its snow."
- The values come from secondary sources until confirmed against ASCE 7-22's text (ANL-001 §3.1, proposal 9).

## Rationale

- A layperson cannot judge exposure categories or roof thermal resistance (D129), and the model has neither.
- The conservative values can only overstate the roof snow load, which matches D129's "appropriate safety margins" and D133's conservative assumptions (lowest grade, unbraced length the story height).
- A sheltered site and a well-insulated roof are plausible for a Vermont straw bale house, so the overstatement is modest.

## Alternatives considered

- **Typical values** (Ce 1.0, Ct 1.1, Cs by its curve): about 0.77 pg at 9/12; less conservative, and a sheltered site would be understated.
- **Ask the owner two plain questions** (trees or buildings close around; roof insulation), stored with the site: more accurate, but a new owner input and a change to the site's storage, which D129 tries to avoid.

## What this does not decide

Unbalanced snow and its winter wind parameter (ANL-001 proposal 5), the minimum roof snow load's slope limit, and confirming the values against the standard (proposal 9).
