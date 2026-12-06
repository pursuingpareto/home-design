# D100 — VS-03 how errors name a proposal's failing step

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** The path syntax by which an `ApplyProposal` rejection names the failing step, which [D092](D092-vs03-applying-a-proposal.md) left to the task file. Chosen as the recommendation of [MODEL-007](../../implementation/tasks/MODEL-007.md) §7.2 (proposal 2), within [D036](D036-error-path-syntax.md) and [D037](D037-error-related-paths.md).

## Decision

A failing step's paths are rooted in the proposal's `steps` list, with `k` the step's zero-based index:

- **Envelope paths** of step `k` are prefixed with `steps[k].`: `steps[3].args.offset_m`, `steps[3].args.x_lines[1].fraction`, `steps[3].type`. That includes the argument paths that interfaces.md §7.1 adds to `related_paths`.
- **Snapshot paths** keep their D036 form (`entities[<id>].offset_m`); they address step `k`'s candidate.
- **Every detail names the step:** a detail whose `path` does not start with `steps[k]` has `steps[k]` in `related_paths` (D037: the step contributes to the issue).
- **The top-level code** is the step's own, as when it is sent alone ([D035](D035-validation-stages-detail-codes.md)).
- **The error envelope is unchanged** (interfaces.md §7): no new field.

Checks on the proposal as a whole use the same root: `steps` for the step count, `steps[k].type` for a step type a proposal may not contain.

## Rationale

- One detail is enough for a client or the engine's repair loop (D097) to find the step and, where one is linked, the argument to correct.
- Prefixing envelope paths keeps a step's `args.…` paths apart from `ApplyProposal`'s own `args.proposal_id`.
- Snapshot paths stay in D036's form, so the browser's mapping from snapshot paths to editor tabs (UI-003, UI-004) keeps working.

## Alternatives considered

- **A top-level `step_index` field** in the error body, with details unchanged: cleaner details, but it changes the error envelope, and a step's `args.offset_m` would be ambiguous with the command's own arguments.
- **Prefixing every path,** snapshot paths too: uniform, but those paths would no longer follow D036, and the browser's path mapping would not recognize them.

## What this does not decide

The detail codes themselves (MODEL-007 §7.1, routine item 9), and how the browser presents a failed step (`UI-005`).
