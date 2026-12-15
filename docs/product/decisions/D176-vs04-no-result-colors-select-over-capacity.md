# D176 — VS-04 results in the views: no colors; select the over-capacity members

**Status:** Confirmed  
**Date:** 2026-12-14  
**Implemented:** [UI-006](../../implementation/tasks/UI-006.md) (2026-12-14).  
**Scope:** How the 2D and 3D views show structural check results. Proposal 4 of [UI-006](../../implementation/tasks/UI-006.md) (§6.2, §17), approved as recommended.  
**Refines:** [D134](D134-vs04-result-wording-and-detail-levels.md) (four result words; no traffic light, because "green looks like approval").

## Decision

- **No member is colored by its result** in the views, so there is no "good" color.
- **Show them** (in the structure summary, and over the members table's Over capacity filter) selects **every over-capacity member at once** in the existing selection color, through a new selection kind `members` (a set of IDs) beside UI-003's single `member`.
- A banner over the views says "{n} members over capacity selected", with **Clear**. Clicking a table row still selects one member.

## Rationale

- Where the over-capacity members are is what the views can add; selecting them answers it in one click without a palette that reads as a traffic light.

## Alternatives considered

- **A switch coloring every member by result, with a legend:** the fullest picture, but any four-color palette reads as a traffic light, and the 85 Not checked members (every brace and sill) would look either alarming or fine.
- **No link to the views:** simplest, but finding 47 over-capacity members means clicking 47 rows.
