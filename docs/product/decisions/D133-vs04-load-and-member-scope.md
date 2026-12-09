# D133 — VS-04 checks: gravity loads, the members checked, and the system's assumptions

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Which loads and members VS-04's checks cover, and how the system supplies the inputs a layperson cannot. Sub-question 5 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) §8.6, within [D129](D129-vs04-system-estimated-loads-and-member-strength.md)–[D132](D132-vs04-site-loads-and-design-value-sources.md). Approved as recommended.

## Decision

### Loads: gravity only

- **Dead load** (below).
- **Live loads:** ASCE 7-22's residential floor live load and roof live load. Rooms are not modeled, so the floor value for living areas applies to every floor, which is conservative and stated.
- **Snow:** balanced and unbalanced snow on the gable roof from the site's ground snow load, per ASCE 7-22 Chapter 7.
- **Combinations:** ASCE 7-22's load combinations for these load types (D130).

The values and the method details (strength or allowable stress design, the roof snow factors) are cited in `ANL-001`.

### Not checked, and listed as `unsupported`

Wind and seismic (no lateral loads and no wind uplift), snow drifts, foundations, connections (D054 gives them no capacities), and bearing at joints. Lateral design concerns the knee braces, the walls, and the connections together, and is a slice of its own.

### Members checked

- **Floor joists, beams, purlins, and principal rafters:** bending, shear, and deflection.
- **Posts:** compression with column stability, with the unbraced length taken as the story height (conservative, stated).
- **Sills** (they bear on the unmodeled foundation) and **knee braces** (they carry lateral load) are listed as not checked.

### Dead loads the system supplies, each shown as an assumption

- **Member self-weight:** volume times a density per species, from NDS specific gravities for timber and from a cited source for other materials.
- **Wall weight:** from each wall's layers. A plastered straw bale wall on Level 1 bears on the Level 1 floor beams, so this matters.
- **Unmodeled roof and floor build-ups** (roofing, decking, floorboards): assumed design dead loads from ASCE 7-22's commentary tables, stated as assumptions.

### Grade when a material has none

The checks assume the **lowest structural grade** the design-value table lists for that species and size class, labeled: "Checks assume the lowest structural grade; graded timber may do better." The model's `Material.grade` field already exists; a command to set it can come later.

## Rationale

- Gravity loads, and snow above all, are the homeowner's question in the first target jurisdiction; lateral design needs braced-frame and connection methods that would roughly double the analysis.
- Dead loads that the system supplies, with stated assumptions, keep the layperson out of the inputs (D129) without leaving out the weight that most distinguishes straw bale.
- Assuming the lowest structural grade is conservative: a real grade can only improve a result.

## Alternatives considered

- **Wind uplift and lateral loads too:** closer to a full structural design, but it needs braced-frame methods and connection capacities.
- **Snow and live loads only,** with dead load omitted or one flat allowance: simpler, but it understates exactly where straw bale is heaviest.
- **An unknown grade as `inputs missing`:** the most cautious, but every check on Reference House 001 would read "inputs missing".

## What this does not decide

The words results use (proposal 3), and whether the layperson assumption also covers prices and carbon factors (sub-question 6, with proposals 4, 5, and 10).
