# D149 — VS-04 checks the rafters' thrust

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Whether VS-04's checks include the axial forces in principal rafters and the eave beams that tie them. Proposal 3 of [ANL-001](../../implementation/tasks/ANL-001.md) (§19). Approved as recommended.  
**Extends:** [D133](D133-vs04-load-and-member-scope.md), which listed bending, shear, and deflection for rafters.

## Decision

- **The rafter pair is analyzed as a three-hinged arch tied by the eave Y beams** (`vs02-frame-1` has no ridge beam; the rafters meet at the peak). Vertical loads give each rafter bending as a simple inclined beam, plus axial compression from the thrust.
- **Rafters** are checked for combined bending and axial compression (NDS 2024 3.9.2, Eq. 3.9-3), with column stability in plane (the rafter's length) and out of plane (the purlin spacing along the slope), as well as shear and deflection.
- **The eave Y beams that tie a rafter pair** are checked for combined tension and bending (NDS 3.9.1, Eq. 3.9-1), besides D133's bending, shear, and deflection.
- **Stated as assumptions:** the tie is continuous through the post on the middle grid line (its joints are not checked, D133), and the thrust is carried by the tie, not by the posts or braces.

## Rationale

- Leaving the compression out would understate the rafters' governing ratio: 1.88 with it against 1.65 for bending alone at D142's test site (ANL-001 §14.2), so a rafter could read "Within estimated loads" when it is not.
- The thrust follows from the frame's own geometry; checking it uses NDS's combined-stress equations, with no new data.

## Alternatives considered

- **D133's three checks only,** with "axial force in rafters and tie beams" listed as not checked: simpler, but it can show an unconservative result.
- **Rafters "Not checked"** until a frame-analysis method exists: honest, but no roof member above the purlins would be checked.

## What this does not decide

Deflection limits (ANL-001 proposal 4) and the connections that carry the thrust, which stay not checked (D133).
