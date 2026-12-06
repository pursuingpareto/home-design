# D094 — VS-03 inspecting a proposal before approval

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** What the user sees before approving a proposal. Chosen as the recommendation of the [VS-03 scope proposal](../../implementation/acceptance-tests/vs-03.md) §10 (proposal 4), within [D091](D091-vs03-slice-boundary.md)–[D093](D093-vs03-proposal-records.md).

## Decision

- **The proposal card** shows:
  - the request;
  - the AI's explanation, labeled as the AI's (routine item 12);
  - the steps in plain words, with their values in the units switch's system (for example, "Set the footprint to 40'-0" × 24'-0""), each with its classification.
- **The server's impact, in the existing confirmation dialog's form:**
  - counts of added, removed, and updated members, connections, walls, and wall framing;
  - changed fields;
  - removed openings, with [D088](D088-vs02b-removed-openings-warning.md)'s warning block;
  - the impacted artifacts.
- **Before and after in 2D and 3D.** The browser can show `plan2d` and `mesh3d` for the proposal's final candidate. They are derived on request through a new read route on the proposal and are not stored. The builders are pure functions of their selections (D061), so no new derivation is needed. The task file measures the time the two views add (a width preview is 168 ms today, vs-03.md §1).
- **Schedules and the estimate are not previewed.** The dialog says which of them change.

## Rationale

- Principle 5 asks for inspectable proposals. Counts and field names alone are hard for a homeowner to check; "add two windows" needs to show where.
- It reuses the dialog the editors already use, so a proposal and a manual edit are reviewed the same way, and reuses the view builders without storing candidate artifacts.
- Leaving schedules and the estimate out keeps the routes and payloads small; a full before-and-after comparison is VS-04's alternatives (FR-09).

## Alternatives considered

- **Diff and dialog only:** no new route, but a homeowner reads counts and field names, not geometry.
- **Every artifact for the candidate,** schedules and estimate included: a full comparison, closer to VS-04's alternatives, with more routes and payloads.
- **Highlight only:** the current views highlight the records a proposal touches. Cheap, but it shows where, not what: an added window or a moved wall is not drawn.

## What this does not decide

The panel's layout, labels, and wording (set in the UI task file, routine item 14), and the time ceilings for the candidate views (routine item 15).
