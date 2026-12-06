# D101 — VS-03 step references: using a record an earlier step created

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** Whether a step of a proposal may use a record that an earlier step of the same proposal creates. Chosen as the alternative of [MODEL-007](../../implementation/tasks/MODEL-007.md) §13 (proposal 3); specified in MODEL-007 §5.5.  
**Amends:** [D092](D092-vs03-applying-a-proposal.md) ("References only to records in the base").

## Decision

- **A step may name the record an earlier step created** by writing, in place of an ID argument, the step reference **`{"created_by_step": j}`**.
  - It is allowed in any UUID argument of a step (`wall_id`, `opening_id`, `section_id`, `assembly_definition_id`).
  - It is valid only when `j` is an earlier step of the same proposal and that step is an `AddSection` or an `AddOpening`, the two commands that create exactly one authored record. Otherwise it is `INVALID_STEP_REFERENCE` at the argument's path.
  - Generated records (members, connections, walls, wall framing) cannot be referenced this way.
- **Resolved by the server** when the steps run: the reference becomes the ID that step `j` minted for its record ([D041](D041-deterministic-id-minting.md)), before the step that uses it is parsed. That step is then validated exactly as if sent alone with the ID (D092), so a reference of the wrong kind or to a record removed in between gets the command's own error.
- **Stored as written:** the proposal record keeps the reference, and the preview's step list shows it; the IDs it resolves to appear in the combined diff.
- **Literal IDs** still name records of the base (D092 otherwise unchanged).

## Rationale

- Requests such as "use 10×10 posts" need a new catalog record and a command that uses it. Reference House 001 v3 has no 10×10 section, so under D092 as written the request could not be one proposal, although [vs-03.md](../../implementation/acceptance-tests/vs-03.md) §8 and [D098](D098-vs03-ai-quality-acceptance.md)'s evaluation set treat it as one.
- D092's reason for the rule was that the engine cannot know minted IDs. A reference by step index needs no ID, so the reason no longer applies, and the approval still covers one revision.
- Measured with a prototype of MODEL-007 §5.3 on Reference House 001 v3: `AddSection {10x10}` then `SetMemberSection {role: POST, section_id: {"created_by_step": 0}}` applies in 146 ms in-process and puts all 24 posts on the new section.

## Alternatives considered

- **Keep D092's rule** (MODEL-007's recommendation): no reference syntax in the step format, the engine's schema, or the step list. "Use 10×10 posts" would become a partial answer, the section added in one proposal and used in a second request after approval, and the vs-03.md and D098 examples would be amended.

## Consequences for later tasks

`AI-001`'s schema for the engine allows step references in UUID arguments, and its context explains them; `API-002` stores and returns them as written; `UI-005` words them (for example, "the section added in step 1").
