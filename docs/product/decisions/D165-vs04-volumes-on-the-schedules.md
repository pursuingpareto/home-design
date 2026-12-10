# D165 — VS-04 volumes and materials on the schedules' aggregates

**Status:** Confirmed  
**Date:** 2026-12-10  
**Scope:** Where `embodied_carbon`'s volumes come from. Proposal 1 of [ENV-001](../../implementation/tasks/ENV-001.md) (§17), approved as recommended.  
**Refines:** [D137](D137-vs04-embodied-carbon.md) ("depending on the two schedules as the estimate does").

## Decision

- **`timber_schedule`'s `aggregates` and `assembly_schedule`'s `framing_aggregates` gain `material_name` and `volume_m3`:** the sum, over the aggregate's members or pieces in the schedule's order (ascending generation key), of `actual_width_m × actual_depth_m × length_m`. Both schedules get a new generator version.
- **Grouping is unchanged:** in schema version 3 every member of one role and section, and every piece of one kind and section, has one material (no command sets a material); a schedule that finds two materials in one aggregate fails (`FAILED`) rather than guessing.
- **`embodied_carbon` depends on the two schedules,** as D137 says, and selects only the fields it reads. The comparison's frame timber volume ([D139](D139-vs04-comparing-alternatives.md)) reads the same figure.

## Rationale

- Keeps D137 as written and gives every reader one source for quantities; the layer volumes are already on the assembly schedule.

## Consequences

- Every stored schedule and estimate becomes stale once (the estimate's selection copies the aggregates), and their golden fingerprints change.

## Alternatives considered

- **Select from the model directly,** as `structural_checks` does: no change to existing artifacts, but it departs from D137 and runs the layer-area logic twice.
- **Volume from the section label** in the estimate's lines: a label does not identify a section's size.
