# MODEL-007 — `ApplyProposal`: applying a proposal's steps as one command

**Status:** Done (2026-12-06). Agreed the same day: proposals 1 and 2 were decided as recommended ([D099](../../product/decisions/D099-vs03-proposal-step-source.md), [D100](../../product/decisions/D100-vs03-proposal-step-error-paths.md)), proposal 3 as the alternative, step references ([D101](../../product/decisions/D101-vs03-step-references.md), amending D092), and routine items 4–11 were approved together, all on 2026-12-06. The contracts are recorded in interfaces.md §2, §3, and §7.1, dependencies.md §4.1, and building-model.md §6.1. Implemented measurements are in §10.  
**Owner module:** `model` (the composite command, its checks, its preview fields, the classification table); `project` (reading a proposal's steps through a step source, §4)  
**Slice:** VS-03 ([vs-03.md](../acceptance-tests/vs-03.md), agreed 2026-12-06)  
**Depends on:** VS-02b (complete). No VS-03 task: this is the first (vs-03.md §19).  
**Unblocks:** `AI-001` (it validates engine output with the same step checks, §5.2), `API-002` (it stores the proposals this command reads, §4), then `UI-005` and `TEST-004`

## 1. Objective and user-visible behavior

Add the composite command of [D092](../../product/decisions/D092-vs03-applying-a-proposal.md), **`ApplyProposal {proposal_id}`**. It reads a proposal's stored steps, runs them in order on chained candidates, each validated exactly as if it were sent alone, and yields **one candidate, one preview, one revision, and one operation**, or nothing at all.

After this task:

- the command set has 15 commands, and `commands.v1.schema.json`, `openapi.v1.json`, and the frontend's `schema.d.ts` include `ApplyProposal` (D028);
- a preview of `ApplyProposal` lists the combined change from the base to the final candidate, exactly the impacted artifacts, and the steps in order with each step's classification;
- every `ApplyProposal` is consequential (classification table `vs03-change-classes-1`), so it commits only with its preview token (D047);
- one `UndoToRevision` reverts an applied proposal (D044).

**User-visible behavior:** none yet. Proposals are stored by `API-002` and produced by `AI-001`, so until `API-002` merges no proposal exists, and every `ApplyProposal` sent to the API is rejected as naming an unknown proposal (§4, proposal 1). The browser has no proposal panel until `UI-005`.

## 2. Inputs and governing documents

- [vs-03.md](../acceptance-tests/vs-03.md): §8 (proposal 2), §7 items 9–13, §15 (AC3-02, AC3-03, AC3-04, AC3-05), §16 (contracts touched), §19 (task breakdown).
- Decisions:
  - [D092](../../product/decisions/D092-vs03-applying-a-proposal.md) (this task's core), [D093](../../product/decisions/D093-vs03-proposal-records.md) (stored, immutable proposals and their lifecycle), [D097](../../product/decisions/D097-vs03-invalid-partial-unsupported.md) (no silent adjustment), [D098](../../product/decisions/D098-vs03-ai-quality-acceptance.md) (the evaluation set; see §13 item 3);
  - [D099](../../product/decisions/D099-vs03-proposal-step-source.md)–[D101](../../product/decisions/D101-vs03-step-references.md), decided from this task's proposals 1–3 (the step source, error paths, and step references; D101 amends D092);
  - [D041](../../product/decisions/D041-deterministic-id-minting.md) (minting), [D044](../../product/decisions/D044-undo-to-revision.md) (undo, and how a command reads a stored input), [D045](../../product/decisions/D045-no-op-commits.md) (no-ops), [D047](../../product/decisions/D047-stateless-preview-tokens.md) (tokens);
  - [D035](../../product/decisions/D035-validation-stages-detail-codes.md)–[D037](../../product/decisions/D037-error-related-paths.md) (stages, detail codes, paths, related paths), [D028](../../product/decisions/D028-pydantic-authoritative-schema.md) (schema export), [D050](../../product/decisions/D050-vs01-authentication-authorization.md) (owner-only), [D056](../../product/decisions/D056-dependency-selectors.md)/[D061](../../product/decisions/D061-vs02-selector-contents.md) (exact impact).
- [interfaces.md](../../architecture/interfaces.md) §2, §3, §4, §7, §7.1; [dependencies.md](../../architecture/dependencies.md) §4.1; [building-model.md](../../architecture/building-model.md) §6.1.
- Precedent: [MODEL-003](MODEL-003.md) (the command pipeline), [MODEL-004](MODEL-004.md) §4.2–4.3 (preview and commit, and loading the undo target), [MODEL-006](MODEL-006.md) (format, codes, and the classification table version).
- Existing code: `backend/src/homedesign/model/commands/propose.py` (`propose`, `CLASSIFICATION`, `CandidateChange`, `_diff`), `commands/envelope.py` (`parse_command`, `COMMAND_ADAPTER`), `commands/mint.py`, `model/codes.py`, `model/limits.py`, `model/schema_export.py`; `project/service.py` (`preview`, `_commit_in`, `_undo_target`); `api/models.py` (`PreviewResponse`).

## 3. Scope

**In scope**

- The `ApplyProposal` envelope and its arguments, in the command parser and the schema export (§5.1, §8).
- The step format: what a stored step is, and how the server turns it into a command (§5.2).
- Running the steps: chaining, minting, all or nothing, and the step checks of D092 (§5.3–5.5).
- The combined preview: diff, impact, steps, and the warning (§6).
- Detail codes and the paths that name a step (§7).
- Classification table `vs03-change-classes-1` (§8).
- The step source: the interface through which the service reads a proposal, an in-memory implementation for tests, and its use in preview and commit (§4, §9).
- Documentation: interfaces.md §2, §3, §7.1; dependencies.md §4.1; building-model.md §6.1.

**Non-goals (later tasks)**

- Proposal records, events, migration `0006`, the proposal routes, `operations.proposal_id`, the history's marks, candidate `plan2d` and `mesh3d`, `AI_UNAVAILABLE`, and `docs/architecture/ai-proposals.md` → `API-002`.
- Writing the `applied` event when an `ApplyProposal` commits → `API-002` (§9.3 says where it hooks in).
- The `ai` module, the engine, the context, repair, and deciding a request's outcome (`proposal`, `no_change`, `invalid`) → `AI-001`. It reuses §5's checks (§5.2).
- The proposal panel → `UI-005`. Traceability, the golden scenario's proposals, property sequences, and budgets → `TEST-004`.
- Any change to the 14 existing commands, their arguments, classes, or errors.
- Snapshot schema: unchanged (version 3, vs-03.md §5).

## 4. Where the steps come from (proposal 1)

D092 has the command read the steps stored with the proposal, "as `UndoToRevision` reads its target", so that `propose()` stays a pure function. Proposal records belong to `API-002` (migration `0006`, D093), which depends on this task. MODEL-007 therefore needs the steps without the table that will hold them.

**Decided (2026-12-06): as recommended** ([D099](../../product/decisions/D099-vs03-proposal-step-source.md)).

**Recommendation** (proposal 1, **Your judgment**; **chosen**):

- **Pure model function.** `propose(base, command, *, actor_id, at, target=None, proposal=None)` gains a `proposal` input, as it has `target` for undo. `proposal` is a small read model, `ProposalInput {proposal_id, project_id, base_revision_id, is_open, steps}`, built by whoever loaded the record. Every check of §5 runs inside `propose`, so it is unit-tested with no store.
- **A step source in `project`.** A protocol, `ProposalSource.get(tx, project_id, proposal_id) -> ProposalInput | None`, injected into `ProjectService(…, proposals=…)`. The service calls it inside the same transaction as the head (preview) or the locked project row (commit), next to `_undo_target`. `is_open` is true when the record's outcome is `proposal` and no `applied`, `rejected`, or follow-up `superseded` event exists (D093).
- **What MODEL-007 ships:** the protocol, a `MemoryProposalSource` for tests (records added by a test helper), and a default of no source, under which every `ApplyProposal` is `DANGLING_REFERENCE` at `args.proposal_id`. That is the truth on `main` until `API-002`: no proposal exists.
- **What `API-002` ships:** the store-backed source over migration `0006`, wired in `api/app.py`, plus the `applied` event in the commit transaction (§9.3).
- **Merge:** MODEL-007 merges on its own. `main` then carries a command that no proposal can satisfy yet; the roadmap's limitations say so until `API-002`.

**Alternatives:**

- **Merge MODEL-007 with `API-002`** on one branch, as MODEL-006 merged with ASM-001: no dormant command on `main`. But `API-002` depends on `AI-001` too (vs-03.md §19), so the branch would carry three tasks, and MODEL-007 could not be reviewed and merged first.
- **MODEL-007 adds a minimal proposals table** (steps only): the command works end to end on `main` sooner, but D093's record would be split across two tasks, and `API-002` would have to amend an applied migration or add a second one for the same record.
- **Keep `ApplyProposal` out of the public parser until `API-002`:** no dormant command in the schema, but the schema export, a deliverable of this task (vs-03.md §19), would move to `API-002`.

## 5. The command

### 5.1 Envelope

```json
{
  "command_id": "…", "project_id": "…", "base_revision_id": "<the proposal's base revision>",
  "type": "ApplyProposal",
  "args": {"proposal_id": "…"}
}
```

- `args` is strict, as for every command: `proposal_id` is a required UUID, and unknown keys are rejected (stage 1).
- `base_revision_id` must be the head, as for any command (`REVISION_CONFLICT`, interfaces.md §7.1), **and** the proposal's base revision (§5.4, check 3).
- `command_hash` covers the envelope, so the preview token binds the approval to the project, actor, base, and `proposal_id`. A proposal's steps never change (D093: append-only records), so `proposal_id` names exactly one list of steps. That is how the token binds "the proposal's exact steps" (vs-03.md item 10).

### 5.2 Steps

- **A stored step is `{type, args}`**, nothing else. `type` is a command type and `args` that command's arguments, exactly as the command set defines them (interfaces.md §2), except that an ID argument may be a step reference (§5.5, [D101](../../product/decisions/D101-vs03-step-references.md)). The envelope fields are the server's: the engine cannot know the base of a later step, which is a candidate revision minted at apply time (D041), and a step has no idempotency of its own.
- **The step type** in `envelope.py`: `ProposalStep`, a strict discriminated union over the 12 allowed types (§5.5), each `{type: Literal[…], args: <that command's args model, with each UUID argument widened to "UUID or step reference">}`. `AI-001` parses engine output with it, and `API-002` stores and returns it, so all three tasks share one definition (D028). The stored step keeps its references as written; they are resolved only when the steps run (§5.3).
- **One validation function.** `AI-001` must not offer an invalid step (AC3-02). It decides validity by running the same function that `ApplyProposal` runs (§5.3) on the head when the proposal is made, so a stored proposal of outcome `proposal` always applies on its base. MODEL-007 exposes that function (illustrative name: `run_steps(base, steps, *, apply_command_id, actor_id, at) -> StepsResult`).

### 5.3 Running the steps

For step `k` (from 0), on the candidate `C(k)` (with `C(0)` the base):

1. **Build its envelope:** `{command_id: mint("proposal-step", project_id, actor_id, apply_command_id, str(k)), project_id, base_revision_id: C(k).revision_id, type, args}`. The step's own command ID is minted from the composite command (D041), so every ID the step creates (sections, openings, revisions, and generated records from `"generation/" + key`) is minted from the `ApplyProposal` command, and two `AddSection` or `AddOpening` steps never mint the same ID. (Measured: under one shared `command_id`, two `AddSection` steps would both mint creation key `"section"` to the same ID.)
2. **Resolve its step references** (§5.5): each `{"created_by_step": j}` becomes the ID step `j` minted for the record it created. The references were checked before any step ran (§5.4, check 5).
3. **Call `propose(C(k), envelope, …)` unchanged.** The step is parsed, applied, regenerated, and validated exactly as if it were sent alone on `C(k)`. A rejection stops the run: the command is rejected with that step's errors (§7.2), and nothing later runs.
4. **Keep** the step's `classification` and `is_noop`, and continue on its candidate `C(k+1)`.

After the last step:

- **The final candidate** is `C(n)`, with its revision metadata replaced: `revision_id = mint("revision", project_id, actor_id, apply_command_id, None)`, `parent_revision_id` = the base, `created_at` = the command's time. The operation ID is minted from the composite command as for any command.
- **Deterministic:** the same command on the same base and proposal yields the same IDs, diff, and candidate, so the commit equals the preview (D041, MODEL-004 §4.3), and replaying the operation log reproduces it (AC-09), given the same proposal records.
- **Consequences of "as if sent alone"** (D092), each pinned by a test:
  - a step that is a no-op on its candidate is accepted and listed with `is_noop: true` (D045);
  - steps that undo each other leave a no-op proposal (measured: moving a window and moving it back gives `is_noop: true` with no changes);
  - a generation key removed by one step and re-added by a later one gets a new ID (D041 applies per step). Measured: removing grid line `x2` and re-adding it at the same fraction gives 92 members and 8 walls new IDs, and the openings of the removed walls stay removed; sent as one `SetTimberGrid`, they would keep their IDs. The combined diff shows exactly this, so the user approves what will happen;
  - an order whose intermediate state is invalid is rejected at the first invalid step (D092).

### 5.4 Order of checks

In `propose`, after the envelope parses and its base matches (unchanged), for `ApplyProposal`:

| # | Check | Result when it fails |
|---|---|---|
| 1 | The proposal exists and belongs to this project | `DANGLING_REFERENCE` at `args.proposal_id` (stage 2), as for an undo target of another project (D044). Another project's proposal looks like a missing one (D050) |
| 2 | The proposal is open (§4) | `PROPOSAL_NOT_OPEN` at `args.proposal_id` (stage 2) |
| 3 | The proposal's base revision equals the command's `base_revision_id` | `REVISION_CONFLICT` (409), no details, as interfaces.md §7.1 has for a stale command. The user asks again (vs-03.md item 10); a proposal is never rebased (D092) |
| 4 | It has 1 to 20 steps | `PROPOSAL_STEP_COUNT` at `steps` (stage 4), `value` the count |
| 5 | Every step parses as a `ProposalStep` (§5.2): its `type` is one of the 12 allowed (§5.5), and each step reference names an earlier step that creates a record | For the first step that does not: a known command type that a proposal may not contain is `PROPOSAL_STEP_NOT_ALLOWED` at `steps[k].type`; an unknown type is `INVALID_ENUM` there, and a malformed argument or reference has its stage 1 code at its path, as for any envelope (stage 1); a reference to a step that is not earlier or creates no record is `INVALID_STEP_REFERENCE` at `steps[k].args.<field>` (stage 2) |
| 6 | Each step in order (§5.3) | That step's errors (§7.2) |

Checks 1–5 are cheap and run before any step, so a proposal that cannot apply costs no regeneration.

### 5.5 What a step may be and reference

- **Allowed types** (D092): every command of `vs02b-change-classes-1` except `CreateReferenceProject` and `UndoToRevision`: `SetFootprintDimensions`, `SetStoryHeights`, `SetGableRoofParameters`, `SetTimberGrid`, `SetMemberSection`, `SetFrameParameters`, `SetConnectionType`, `AddSection`, `SetWallAssembly`, `AddOpening`, `SetOpening`, `RemoveOpening`. `ApplyProposal` is not in that table, so a proposal never contains a proposal.
- **Records created by earlier steps: step references** ([D101](../../product/decisions/D101-vs03-step-references.md), amending D092's "references only to records in the base"). Any UUID argument (`wall_id`, `opening_id`, `section_id`, `assembly_definition_id`) may be written as **`{"created_by_step": j}`** instead of an ID: "the record that step `j` created".
  - **Which steps create a record:** `AddSection` (a `Section`, creation key `"section"`) and `AddOpening` (an `Opening`, creation key `"opening"`). Each creates exactly one authored record, so the reference needs no more than `j`. Generated records (members, connections, walls, wall framing) are never referenced this way.
  - **Resolution:** the ID is `mint("entity", project_id, actor_id, <step j's command ID>, <creation key>)`, exactly the ID step `j` minted (§5.3), computed without reading `C(k)`. It is substituted before step `k` is parsed, so step `k` is then validated as sent alone with that ID: a reference of the wrong kind (`wall_id: {"created_by_step": 0}` for an `AddSection`) is the command's own `WRONG_REFERENCE_KIND`, and a record removed by a step in between is its `DANGLING_REFERENCE`.
  - **Shape:** a strict object with the one key `created_by_step`, a non-negative integer. It is valid only when `j < k` and step `j` is an `AddSection` or `AddOpening`; otherwise `INVALID_STEP_REFERENCE` at the argument's path (§7.1).
  - **Literal IDs** still name records of the base. A literal ID of a record an earlier step created cannot occur in a stored step: it is minted from the `ApplyProposal` command, which does not exist when the proposal is stored. A step reference is the only way to name such a record.
  - **Measured:** "use 10×10 posts" as `AddSection {10x10}` then `SetMemberSection {role: POST, section_id: {"created_by_step": 0}}` applies in 146 ms in-process and puts all 24 posts on the new section (prototype of §5.3 with this resolution).
- **Grid line IDs are not records** (D042). A step may name a line an earlier step added (`x4`), as the same `SetTimberGrid` sent alone on that candidate may.
- **Never adjusted:** no step's value is changed to make it fit (D097).

## 6. The preview

`ApplyProposal` returns the interfaces.md §3 preview, with these meanings:

- **`changes`, `members`, `connections`, `walls`, `wall_framing`** compare the base with the final candidate (D092). A record added and then removed inside the proposal is not listed. Removed openings appear in `changes`, so the dialog's removed-openings warning works unchanged ([D088](../../product/decisions/D088-vs02b-removed-openings-warning.md)).
- **`impacted_artifacts`** is computed by the existing service call on the base and the final candidate, so it is exact over the whole proposal (AC2-04, D056, D061).
- **`classification`** is `consequential` and `classification_version` is `vs03-change-classes-1` (§8). `confirmation_required` follows the existing rule: true unless the proposal is a no-op (D045).
- **`is_noop`** is true when the final candidate's content equals the base's (D045): `revision_id` is `null`, and a commit writes a `noop` operation and no revision. Making sure such a proposal is never *offered* for approval is `AI-001`'s (it records the outcome `no_change`, D092).
- **`steps`** (new): the steps in order, each `{type, args, classification, is_noop}`, with `args` as stored (a step reference stays `{"created_by_step": j}`; the IDs it resolves to appear in the combined diff), with `classification` from `vs03-change-classes-1` and `is_noop` from §5.3. The preview thus shows what is approved even though `command_hash` covers only `proposal_id`.
- **`warnings`** are `PRELIMINARY_UNVERIFIED` and **`AI_GENERATED_UNVERIFIED`**, with the message of vs-03.md item 12: "This proposal was written by an AI. Its explanation has not been checked; the listed changes are what the server computed."
- **Other commands:** `steps` is present and `null`, and `warnings` is unchanged. A required, nullable field keeps the generated client's type explicit, as `walls` was added for every command (MODEL-006 §8.6).

The token, `expires_at`, and `revision_id` follow D041 and D047 unchanged.

## 7. Errors

### 7.1 New detail codes

Each belongs to one stage, which sets the top-level code (D035). They join `codes.py` and building-model.md §6.1.

| Code | Stage | Meaning | Path |
|---|---|---|---|
| `PROPOSAL_NOT_OPEN` | 2 | The proposal's outcome is not `proposal`, or it was applied, rejected, or superseded by a follow-up (D093) | `args.proposal_id` |
| `PROPOSAL_STEP_COUNT` | 4 | Fewer than 1 or more than 20 steps (D092), as `ENTITY_COUNT` is for records | `steps`; `value` is the count |
| `PROPOSAL_STEP_NOT_ALLOWED` | 1 | A step's type is a command a proposal may not contain (D092) | `steps[k].type`; `value` is the type |
| `INVALID_STEP_REFERENCE` | 2 | A step reference names step `j` that is not earlier than its own step, or that is not an `AddSection` or `AddOpening` ([D101](../../product/decisions/D101-vs03-step-references.md)) | `steps[k].args.<field>`; `value` is `j`; `related_paths` has `steps[j]` when that step exists |

An unknown proposal or one of another project reuses `DANGLING_REFERENCE`, and a stale one `REVISION_CONFLICT` with no details (§5.4). No detail code is added for staleness: interfaces.md §7.1 gives `REVISION_CONFLICT` no details, and both causes mean "ask again".

The cap is `PROPOSAL_MAX_STEPS = 20` in `model/limits.py`, citing D092, so `AI-001` imports the same constant.

### 7.2 Paths that name the step (proposal 2)

D092 requires a failing step to be named by its index, with the path syntax set here. A step's errors come from `propose`: envelope paths (`type`, `args.offset_m`) and snapshot paths (`entities[<id>].offset_m`) on that step's candidate.

**Decided (2026-12-06): as recommended** ([D100](../../product/decisions/D100-vs03-proposal-step-error-paths.md)).

**Recommendation** (proposal 2, **Your judgment**; **chosen**): the step's paths are rooted in the proposal's `steps` list:

- **Envelope paths** of step `k` are prefixed with `steps[k].`: `steps[3].args.offset_m`, `steps[3].args.x_lines[1].fraction`, `steps[3].type`. That includes the argument paths that §7.1 of interfaces.md adds to `related_paths`.
- **Snapshot paths** keep their D036 form; they address step `k`'s candidate.
- **Every detail names the step:** a detail whose `path` does not start with `steps[k]` gets `steps[k]` in `related_paths` (D037: the step contributes to the issue). A client or the engine finds the step from any one detail.
- **The top-level code** is the step's own (D035), as when it is sent alone.

Example: step 3 moves a window into a brace. The detail is `{path: "entities[<opening>].offset_m", code: "OPENING_CROSSES_BRACE", related_paths: ["…knee_brace_leg_m…", "steps[3]", "steps[3].args.offset_m"]}` (abridged) under `UNSUPPORTED_CONFIGURATION`.

**Alternatives:**

- **A new top-level `step_index` field** in the error body, with the step's details unchanged (`args.offset_m`). Cleaner details, but it changes the error envelope of interfaces.md §7, and `args.offset_m` would then be ambiguous with `ApplyProposal`'s own `args.proposal_id`.
- **Prefixing every path,** snapshot paths too (`steps[3].entities[<id>].offset_m`): uniform, but those paths no longer follow D036, and the browser's mapping from snapshot paths to tabs (UI-003, UI-004) would not recognize them.

## 8. Classification and schema export

**`vs03-change-classes-1`** (vs-03.md item 13) replaces `vs02b-change-classes-1` in dependencies.md §4.1 and in `CLASSIFICATION_VERSION`. It keeps every row and adds one:

| Command | Class | Reason |
|---|---|---|
| `ApplyProposal` | consequential | The AI, not the user, chose the edit, so approval always goes through the preview token, whatever its steps' classes (vs-03.md item 10, D092) |

Every preview and commit records the new version, including those of the 14 existing commands, whose classes do not change.

**Schema export (D028):** `ApplyProposal` joins `COMMAND_ADAPTER` and `COMMAND_TYPES`, so `commands.v1.schema.json` gains its envelope; `PreviewResponse` gains `steps` (§6), so `openapi.v1.json` and `frontend/src/api/schema.d.ts` are regenerated with their drift checks. `ProposalStep` (§5.2) enters the published schemas when `API-002`'s routes reference it.

## 9. Service integration

### 9.1 Preview

As today (MODEL-004 §4.2), plus: for `ApplyProposal`, read the proposal through the step source in the same transaction as the head, and pass it to `propose`. The service adds `impacted_artifacts`, the token, and `expires_at` unchanged. A preview writes nothing.

### 9.2 Commit

As today (MODEL-004 §4.3; idempotency, base, command, token, write), with the proposal read inside the locked transaction. The operation row stores the `ApplyProposal` envelope, so the audit already names the proposal; the dedicated `operations.proposal_id` column is `API-002`'s. The history's `command_type` is `ApplyProposal`.

The commit re-runs every step while holding the project's row lock: about 2 s for 20 steps in-process (§10). With owner-only projects (D050) that blocks only the owner's own concurrent commits.

### 9.3 For `API-002`

The commit transaction gets a hook after the revision is written, where `API-002` appends the `applied` event with the new revision. A rejection there (for example, a concurrent `rejected` event) must roll back the whole commit. MODEL-007 leaves the hook empty and documents it.

## 10. Measurements

Measured on this branch's base (`f429d79`, 2026-12-06), in-process with the memory store, Apple A18 Pro, median of 5, with a prototype that runs §5.3 over the existing `propose()` and computes the combined diff and `impacted_artifacts` (script in the hand-over note, not in the repository). Bodies are the diff, impact, and step list only, as compact JSON.

| Case | Time | Of which steps | Body | Impacted |
|---|---|---|---|---|
| 1 step: `SetOpening` | 163 ms | 137 ms | 0.65 kB | `assembly_schedule`, `mesh3d`, `plan2d` |
| 3 steps: `SetWallAssembly`, `SetOpening`, 40'-0" wide | 439 ms | 382 ms | 106 kB | all five |
| 19 steps: remove every window | 1,758 ms | 1,679 ms | 21 kB | all but `timber_schedule` |
| 20 steps: `SetOpening` on every opening | 2,013 ms | 1,921 ms | 7.4 kB | all but `timber_schedule` |

For comparison, the service's preview of the same single `SetOpening` took 181 ms.

**Implemented (2026-12-06,** on `ea3d6c9` plus this task's change, same machine, median of 5): `propose` with the `ApplyProposal` command, and the service's preview (which adds `impacted_artifacts` and the token). Body is the diff, impact, and step list, now with each step's `args`.

| Case | `propose` | Service preview | Body |
|---|---|---|---|
| 1 step: `SetOpening` | 113 ms | 181 ms | 0.77 kB |
| 3 steps: `SetWallAssembly`, `SetOpening`, 40'-0" wide | 345 ms | 431 ms | 106 kB |
| 19 steps: remove every window | 1,540 ms | 1,634 ms | 22 kB |
| 20 steps: `SetOpening` on every opening | 1,820 ms | 1,920 ms | 10 kB |
| 2 steps: "use 10×10 posts" (§5.5) | 220 ms | 293 ms | 3.6 kB |

The same `SetOpening` sent alone previews in 162 ms, and committing the 20-step proposal (re-running the steps under the row lock, then deriving the artifacts) took 1,973 ms. The figures are in line with the prototype's; the 10×10 case is slower than the prototype's 146 ms because that figure covered the steps only, not the final diff. Preview and commit each run the steps once, so a 20-step proposal costs about 4 s in-process from preview to commit. The cap of 20 keeps that bounded; `TEST-004` measures on CI and sets the ceilings (vs-03.md item 15).

## 11. Acceptance criteria and automated tests

Against the memory store and PostgreSQL where the service is involved, with `MemoryProposalSource`:

1. **Parsing (AC3-02):** `ApplyProposal` parses with a UUID `proposal_id`; a missing, malformed, or extra argument is rejected at its path (stage 1).
2. **Chained equals sequential:** for a set of multi-step proposals over every allowed type, the final candidate equals committing the steps one at a time with the §5.3 envelopes, byte for byte (canonical form), and the IDs a step creates are those §5.3 mints.
3. **One revision, one operation (AC3-03):** committing a 3-step proposal advances the head by exactly one revision with the preview's `revision_id`, and writes one `committed` operation whose stored command is the `ApplyProposal` envelope.
4. **All or nothing (AC3-03):** a proposal whose last step fails is rejected, the head and stored rows are unchanged except one `rejected` audit row, and the error names that step (§7.2). Also for a failing first and middle step.
5. **Each step validated as sent alone (AC3-02):** for each step error code reachable by the existing commands (stage 1–5, including a fit error from a frame step), the step's details equal the command's own when sent alone on the same candidate, with only the §7.2 path changes.
6. **Order matters (D092):** two openings in one wall swapping positions in two steps is rejected at step 0 (`OPENINGS_OVERLAP`), whichever moves first; on a wall with room, the same result through a free position in three steps is accepted.
7. **Checks 1–5 (§5.4):** unknown proposal, another project's proposal, a closed proposal (each of applied, rejected, superseded, and outcomes `no_change` and `invalid`), a stale proposal (`REVISION_CONFLICT`, no details), 0 and 21 steps, and `CreateReferenceProject`, `UndoToRevision`, and an unknown type as a step (`INVALID_ENUM`), each with its code and path. 20 steps are accepted.
8. **Step references (§5.5, D101):** "use 10×10 posts" (`AddSection`, then `SetMemberSection` with `{"created_by_step": 0}`) applies and puts every post on the new section, and the preview's `steps` keeps the reference as stored; a reference to an `AddOpening` works for `SetOpening` and `RemoveOpening`; a reference to the same or a later step, to a step past the end, or to a step that creates nothing is `INVALID_STEP_REFERENCE`; a reference of the wrong kind is `WRONG_REFERENCE_KIND` and one to a record removed in between is `DANGLING_REFERENCE`, each as the command sent alone; a malformed reference (an extra key, a negative or non-integer `j`) is rejected at stage 1; a step naming a grid line added by an earlier step is accepted.
9. **Preview (AC3-04):** the combined `changes` and generated diffs compare base and final; a record added and removed inside the proposal is absent; `impacted_artifacts` equals the artifacts whose payloads differ (the AC2-04 check); `steps` lists type, args, classification, and `is_noop`; both warnings are present; the preview validates against OpenAPI; and the commit produces exactly the previewed IDs.
10. **Always consequential (AC3-03):** an all-routine proposal (19 `RemoveOpening` steps) commits only with its token: `PREVIEW_REQUIRED` without one, and the D047 matrix (expired, tampered, other actor, other proposal ID) applies.
11. **No-ops (D045):** a proposal whose steps cancel out previews `is_noop: true` and commits as `noop` with no revision; a no-op step inside a changing proposal is listed with `is_noop: true`.
12. **Undo (AC3-05):** one `UndoToRevision` after an applied proposal restores the base's content with original IDs.
13. **Replay (AC-09):** replaying an operation log that contains an `ApplyProposal` into a fresh store, with the same proposal source, reproduces identical revisions.
14. **Idempotency:** a retried `ApplyProposal` commit with the same `command_id` replays (200) without re-reading the proposal's state.
15. **No source:** with no step source configured, `ApplyProposal` is `DANGLING_REFERENCE` at `args.proposal_id` through the service and the API.
16. **Classification:** the table in code matches dependencies.md §4.1 (`vs03-change-classes-1`), and every preview and commit records it.
17. **Robustness:** a never-raises property test sends random step lists (valid and invalid steps from the existing command strategies, 0 to 25 steps) through `propose`; every accepted candidate re-validates.
18. **Schemas:** `commands.v1.schema.json`, `openapi.v1.json`, and `schema.d.ts` are current (drift checks); building-model.md §6.1 matches `codes.py` (the existing test).

The property sequences over proposals and the budgets are `TEST-004`'s (vs-03.md §17).

## 12. Implementation guidance (not prescriptive)

- **Where:** the envelope, `ProposalStep`, and `ProposalInput` in `commands/envelope.py`; the step runner and checks in `commands/propose.py` (or a new `commands/proposal.py` that `propose` calls); the source protocol and `MemoryProposalSource` in `project/` (for example `project/proposals.py`); the new codes in `codes.py`; the cap in `limits.py`.
- **`CandidateChange`** gains `steps` (empty for other commands, serialized as `null`) and per-command warnings; `to_preview_dict` emits them.
- **Path rewriting** (§7.2) is a small function over a step's `ValidationResult`, applied once at the point of rejection.
- **No speed work** beyond the existing pipeline: each step costs what it costs alone. If profiling shows `model_dump`/`model_validate` between steps matters, keep the draft as a dict between steps; measure first.
- **Frontend:** only the regenerated `schema.d.ts` and any fixture that builds a `PreviewResponse` (it needs `steps: null`). No component changes.

## 13. Proposals for approval

**Your judgment** (one at a time, in this order):

1. ~~**How the command gets its steps before `API-002`** (§4).~~ **Approved: [D099](../../product/decisions/D099-vs03-proposal-step-source.md)** (2026-12-06), as recommended. *Recommendation:* a `proposal` input to the pure `propose()`, a `ProposalSource` interface in `project` read inside the preview and commit transactions, a `MemoryProposalSource` for tests, and no source on `main` (every `ApplyProposal` names an unknown proposal) until `API-002` adds the store-backed source; MODEL-007 merges on its own. *Alternatives:* one branch with `API-002` (and so `AI-001`); a minimal proposals table in MODEL-007; keeping the command out of the parser until `API-002`.
2. ~~**How errors name the failing step** (§7.2).~~ **Approved: [D100](../../product/decisions/D100-vs03-proposal-step-error-paths.md)** (2026-12-06), as recommended. *Recommendation:* the step's envelope paths are prefixed `steps[k].`, snapshot paths keep their D036 form, and every detail has `steps[k]` in its path or `related_paths`; no change to the error envelope. *Alternatives:* a top-level `step_index` field; prefixing every path.
3. ~~**A step that uses a record an earlier step created.**~~ **Decided (2026-12-06): the alternative, step references** ([D101](../../product/decisions/D101-vs03-step-references.md), amending D092). D092 had decided that a step may reference only records in the base, because the IDs a step creates are minted at apply time and unknown to the engine. But vs-03.md §8 says `AddSection` is allowed "so 'use 10×10 posts' can add the section and then set it", and D098's evaluation set lists "10×10 posts (adds the section)" as supported. Reference House 001 v3 has no 10×10 section (its sections are 8x8, 8x12, 4x8, 8x10, 6x8, 4x6, 2x6, 2x8, and 1.5x18), and `SetMemberSection` needs the new section's ID, so under D092 that request could not be one proposal.
   - *Recommended, not adopted:* **keep D092's rule** (§5.5). "Use 10×10 posts" becomes a partial answer (D097): the proposal adds the section, and the explanation and the unsupported-part field say that using it for the posts is a second request after approval. vs-03.md §8's sentence is corrected, and D098's strawman example is marked partial. *Why:* D092's rule is a decision, and the example is a strawman (D098 says its requests are); it keeps the stored step format, the engine's schema, and the step list free of a reference syntax.
   - *Alternative, **chosen**:* **allow a reference to an earlier step's record**: an ID argument may be written `{"created_by_step": j}`, replaced by the server with the ID that step `j` (an `AddSection` or `AddOpening`, `j < k`) minted, before step `k` is parsed, so the step is still validated as sent alone. "Use 10×10 posts" is then one proposal. It amends D092, and adds that syntax to the step format (`AI-001`'s schema, `API-002`'s records, and `UI-005`'s step wording, "the section added in step 1"). Specified in §5.5.

**Routine** (they follow from D041, D044, D045, D047, D050, D092, D093, D097, vs-03.md items 9–13, and the MODEL-003, MODEL-004, and MODEL-006 patterns). **All eight approved together (2026-12-06).**

4. **Envelope and binding** (§5.1): strict `{proposal_id}`; the command's base must be the proposal's base; `command_hash` and the token bind `proposal_id`, which names immutable steps (D093).
5. **Step format and shared validation** (§5.2): a stored step is `{type, args}`, with D101's step references allowed in UUID arguments; `ProposalStep` is a union of the 12 allowed types; `AI-001` validates with the same function.
6. **Running and minting** (§5.3): steps run in order with `propose()` unchanged on chained candidates; each step's command ID is minted from the composite command (`"proposal-step"`, index), and the final revision and operation IDs from the composite command; the listed consequences (no-op steps accepted, cancelling steps give a no-op, re-added keys get new IDs).
7. **Checks and their order** (§5.4–5.5): unknown or foreign proposal is `DANGLING_REFERENCE`; a stale proposal is `REVISION_CONFLICT` with no details; the allowed types; grid line IDs are not records; no adjustment.
8. **Preview** (§6): combined diff and exact impact; the new `steps` field (`null` for other commands); `AI_GENERATED_UNVERIFIED` with item 12's text.
9. **Detail codes** (§7.1): `PROPOSAL_NOT_OPEN`, `PROPOSAL_STEP_COUNT`, `PROPOSAL_STEP_NOT_ALLOWED`, `INVALID_STEP_REFERENCE` (D101), their stages, and `PROPOSAL_MAX_STEPS = 20` in `limits.py`.
10. **Classification and export** (§8): `vs03-change-classes-1` with `ApplyProposal` consequential; regenerated command schema, OpenAPI, and `schema.d.ts`.
11. **Service integration** (§9): the proposal read inside the preview and commit transactions; the audit through the stored envelope; the `applied`-event hook left for `API-002`.

The judgment items are recorded as [D099](../../product/decisions/D099-vs03-proposal-step-source.md)–[D101](../../product/decisions/D101-vs03-step-references.md). The approved contracts are recorded in interfaces.md §2, §3, and §7.1, dependencies.md §4.1, and building-model.md §6.1, each marked "not yet implemented" and kept out of the tables that tests compare with the code (the §6.1 code table and the §4.1 classification table); the implementation moves the new codes and the `ApplyProposal` row into those tables and removes the markers. **Done (2026-12-06):** the codes and the row are in those tables, and the markers are gone.

**Noted for later task files** (not MODEL-007 questions):

- **`AI-001`:** a proposal whose steps are each valid but cancel out is a no-op (measured, §5.3); the engine side must record it as `no_change`, using `is_noop` from the same function (§5.2), so it is never offered (D092).
- **Step references (D101) in later tasks:** `AI-001`'s schema for the engine allows `{"created_by_step": j}` in UUID arguments and its context says so; `API-002` stores and returns steps with their references as written; `UI-005` words them (for example, "the section added in step 1").
- **`API-002`:** the `applied` event joins the commit transaction (§9.3); a concurrent reject and apply must serialize on the project row, as commits do. The read route can return the steps in the `ProposalStep` form.
- **`TEST-004`:** the property "`ApplyProposal`'s candidate equals applying its steps one at a time" (vs-03.md §17) holds exactly with §5.3's step envelopes; with fresh command IDs per step it holds up to minted IDs.

## 14. Definition of done

- All §11 tests pass; `scripts/check.sh` and CI pass.
- interfaces.md, dependencies.md, and building-model.md are updated for the approved items, and the decisions for the judgment items are recorded from D099. The roadmap is updated, including the limitation that `ApplyProposal` has no proposals to read until `API-002`.
- Changed files, tests, limitations, and next steps are summarized (AGENTS.md).
