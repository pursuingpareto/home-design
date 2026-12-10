# D166 — VS-04 carbon lines on the estimate's keys, with a summary per material

**Status:** Confirmed  
**Date:** 2026-12-10  
**Scope:** What a line of `embodied_carbon` is. Proposal 2 of [ENV-001](../../implementation/tasks/ENV-001.md) (§17), approved as recommended.  
**Refines:** [D137](D137-vs04-embodied-carbon.md) ("lines per material and connection type").

## Decision

- **Lines on today's estimate keys** (`timber.<ROLE>.<section>`, `wallframing.<KIND>.<section>`, `assembly.<label>.<layer>`, `connection.<TYPE>`), in the estimate's order, each naming its material and giving its volume in m³ (or count for a connection type).
- **A summary per material and per connection type** beside the lines: total volume, factor, source, and ranges, as sums of the lines. Factors stay keyed by material and connection type (D137).

## Rationale

- Cost and carbon line up line by line, for the detailed view and the comparison; a homeowner sees which part of the frame carries the carbon, and each factor's source is shown once.

## Alternatives considered

- **Lines per material only:** compact, D137's words, but no per-part view and no pairing with cost lines.
- **Estimate-key lines without a summary:** the same factor and source repeated on every timber line.
