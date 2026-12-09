# D134 — VS-04 check results: four plain words for the layperson, a detailed view for an engineer

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** What check results say, at which level of detail, and their assurance status. Proposal 3 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) (§9), revised for [D129](D129-vs04-system-estimated-loads-and-member-strength.md)–[D133](D133-vs04-load-and-member-scope.md) and approved with the product owner's direction below.

## Product owner direction

**Several levels of granularity.** The layperson designing a home sees very simple results; a **detailed view**, which the user can show to an engineer, gives the full information.

## Decision

### The simple view (the default)

- **Each checked member has one of four results,** in these words:
  - **"Within estimated loads"**;
  - **"Over capacity"** (with the advice "needs a larger member or a professional's design");
  - **"Not checked"** (with a one-line reason, for example "wind loads are not checked yet");
  - **"Missing information"** (with what is missing, for example "no site set").
- **No verdict for the whole house.** The summary counts each result, for example "40 members checked: 38 within estimated loads, 2 over capacity; 85 members and every connection not checked", and what was not checked is always as visible as what was.
- **A standing notice:** "Automated estimate on assumed loads and materials. Not reviewed by a licensed engineer, and not a code-compliance check. Have a licensed professional review the design before building."
- **Never** "pass", "OK", "adequate", "safe", "compliant", "verified", or "approved".

### The detailed view (for an engineer)

Everything needed to redo each check:

- per member: its span, tributary width, loads by type, the governing load combination, the demands (moment, shear, deflection, axial load), the capacities with each adjustment factor, and the ratio for each check;
- the basis: the standards and editions (ASCE 7-22, NDS 2024, D130), the method and its version, the site's derived values (ground snow load, elevation, and the lookup's date; never the coordinates, D131), and the design-value rows used with their table citations (D132);
- every assumption (D133): the assumed grade, the assumed roof and floor build-ups, the post unbraced length, the live loads applied to every floor;
- every check not made, with its reason.

The detailed view is a page the user can open and print from the browser. A formal engineering review package (FR-10), and its file format (open question 9), wait for VS-05.

### Assurance

The checks artifact states `assurance: "automated-preliminary"`, principle 7's "automatically analyzed". Only VS-06's professional review can make a result "professionally verified". The envelope keeps `suitability: "preliminary"` and every claim false (AC-08).

## Rationale

- A homeowner needs to know where the design stands, not how a capacity is adjusted; an engineer needs the opposite, and the same artifact can serve both.
- Showing every input, assumption, and intermediate value lets a professional verify or correct the estimate, which is how D006's automated engineering reaches professional verification.
- Fixed words, and no whole-house verdict, keep "within estimated loads" from being read as "safe to build".

## Alternatives considered

- **Pass and fail:** familiar, but "pass" reads as "safe to build".
- **Percentages only:** neutral, but a layperson cannot tell whether 138% is bad, and "not checked" still needs words. Percentages are in the detailed view.
- **A traffic light** (green, amber, red): easy to scan, but green looks like approval, and the amber threshold would be a new number with no source.
- **A downloadable report now:** waits for VS-05's documents and open question 9's formats.
