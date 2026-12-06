# D092 — VS-03 applying a proposal: one composite command, one revision, all or nothing

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** How a proposal of several commands is previewed, approved, and applied, and what it may contain. Chosen as the recommendation of the [VS-03 scope proposal](../../implementation/acceptance-tests/vs-03.md) §8 (proposal 2), within [D091](D091-vs03-slice-boundary.md).  
**Amended by:** [D101](D101-vs03-step-references.md) (2026-12-06): a step may name the record an earlier `AddSection` or `AddOpening` step created, with `{"created_by_step": j}`.

## Decision

- **One composite command, `ApplyProposal {proposal_id}`** (working name; the task file sets the final name). A proposal's steps are stored with the proposal and never change. The command reads them as `UndoToRevision` reads its target (D044), so `propose()` stays a pure function of a snapshot and a command. The steps run in order, each on the previous step's candidate. The result is **one candidate, one preview, one revision, and one operation**, so one `UndoToRevision` reverts an applied proposal.
- **All or nothing.** Approval applies every step or none. A step that fails rejects the whole command, and the error names the step by its index (path syntax set in the task file).
- **Each step is validated** on its own candidate, exactly as when sent alone, with errors that name the step and field. An order of steps whose intermediate state is invalid (for example, two openings swapping positions) is rejected, so the engine must order its steps.
- **Combined preview.** `changes`, `members`, `connections`, `walls`, and `wall_framing` compare the base with the final candidate; a record added and then removed inside the proposal is not listed. `impacted_artifacts` is exact over the whole proposal (AC2-04, D056, D061). The preview also lists the steps in order, with each step's classification.
- **Always consequential.** Approval always goes through the preview token (D047), whatever the classification of the steps, because the AI, not the user, chose the edit.
- **Allowed steps:** every command of `vs02b-change-classes-1` except `CreateReferenceProject` (the project exists) and `UndoToRevision` (undo stays the user's). `AddSection` is allowed. A price-book change is not a command and cannot be proposed.
- **References only to records in the base** (amended by [D101](D101-vs03-step-references.md): or, through a step reference, to the record an earlier `AddSection` or `AddOpening` step created). A step may not reference a record that an earlier step of the same proposal creates. IDs a step creates are minted from the proposal's command (D041) and are not known to the engine.
- **At most 20 steps.** The cap limits one proposal's size and time (the command runs at preview and again at commit, MODEL-004 §4.3), not the model's size. It covers "remove every window" (19 steps) and one opening per wall (20) on Reference House 001 v3.
- **No change:** a proposal whose final candidate equals the base is reported as "no change" and is not offered for approval (D045).

## Rationale

- It meets principle 5: one approval, one revision, one undo, and the user approves exactly what the server computed.
- It reuses `propose()`, validation, the preview, impact, and the token unchanged; only the composite command is new.
- Storing the steps with the proposal keeps provenance on the server: a client cannot label an arbitrary batch as a proposal.
- Validating each step gives errors that name a step, at the cost of one validation per step. Measured in-process on Reference House 001 v3: 3 chained steps 336 ms, 20 steps 1,848 ms, 50 steps 4,689 ms (vs-03.md §1).

## Alternatives considered

- **One revision per step, committed in sequence under one approval:** no composite command, but not atomic (a later step can fail after earlier ones are committed), with intermediate revisions and several undos to revert.
- **`ApplyProposal {steps}`, with the steps in the arguments:** self-contained, but any client could send a batch labeled as a proposal.
- **Validating only the final candidate:** accepts any step order and costs one validation, but errors could not name a step.
- **Approving a subset of steps:** each subset needs its own validation and preview, and later steps may depend on earlier ones; a follow-up request gives the same result.
- **Editing a step's values before approval:** the result would no longer be the AI's proposal, so its provenance would need a third state; applying and then using the editors gives the same result.
- **Rebasing a stale proposal onto the new head automatically:** it would apply commands to a model the AI did not see (principle 3); asking again re-reads the head.

## What this does not decide

The proposal record and its lifecycle (proposal 3), what the user sees before approval (proposal 4), the engine (proposal 5), and how invalid steps are repaired or reported (proposal 7). The classification table version that adds the composite command is routine item 13.
