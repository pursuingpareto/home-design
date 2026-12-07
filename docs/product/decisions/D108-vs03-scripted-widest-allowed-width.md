# D108 — VS-03 the scripted "as wide as allowed" row repairs to 72'-0"

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** One row of the scripted engine's table ([AI-001](../../implementation/tasks/AI-001.md) §7.1). Decided by the product owner while implementing AI-001.  
**Amends:** AI-001 §7.1 (the row "Make it 90 feet wide, or as wide as allowed": "90', then 80'").

## Finding

On Reference House 001 v3, an 80'-0" footprint with the current three-bay grid makes 26'-8" bays, over the 24'-0" bay maximum ([D032](D032-vs01-numeric-bounds.md)). `run_steps` rejects it with `OUT_OF_SUPPORTED_RANGE` at the grid's `x_lines`, so the row as written would end `invalid`, not as the `proposal` after one repair that the table states.

## Decision

The row's repair reply is **72'-0"** (21.9456 m), the widest the current three-bay grid allows (three 24'-0" bays): one `SetFootprintDimensions` step. The row's outcome is unchanged: a `proposal` after one repair, whose failed attempt holds the 90'-0" errors.

## Alternatives considered

- **80'-0" after a `SetTimberGrid` step that adds a fourth bay** (accepted by `run_steps`): keeps 80', but changes the frame layout, which the request did not ask for.
- **40'-0"**, as in the draft's measurement: valid, but not "as wide as allowed".
