# Interfaces and contracts — design specification

**Version:** 0.2 draft · **Status:** Proposed API contracts for VS-01; subject to implementation review.

## 1. Ownership and boundaries

- `project`: identity, authorization, current head, revision persistence; since VS-03, the append-only proposal records and events, the store-backed step source, and the proposal service that calls `ai`'s `decide` ([ai-proposals.md](ai-proposals.md) §7–§11, [API-002](../implementation/tasks/API-002.md)). `project` may import `ai`; `ai` imports nothing from `project`. Since VS-04, the private site's table (`sites`), its store methods, and the site service (`set_site`, `get_site`, `delete_site`, and `site_inputs`, the only way an analysis reads the site), which calls `site`'s lookup ([analysis.md](analysis.md) §2, [SITE-001](../implementation/tasks/SITE-001.md)). Since ALT-001, alternatives (records, versions, events, the store-backed step source, and the alternative service), targets, the comparison service, and the data readiness list ([alternatives.md](alternatives.md), [ALT-001](../implementation/tasks/ALT-001.md)); `ai` imports none of them.
- `analysis` (VS-04, [ANL-001](../implementation/tasks/ANL-001.md)): the load model, ASCE 7-22 gravity loads and ASD combinations, NDS 2024 member checks, the design-value and dead-load tables with their test sets and `AnalysisSettings` (`HOMEDESIGN_ANALYSIS_TABLES`), and the `structural_checks` selector, builder, and derivation ([analysis.md](analysis.md) §3–§8). It reads the site only through `SiteInputs`'s fingerprint fragment, and imports nothing from `project`, `api`, or `ai`, from `dependencies` only the registry's types, and from `site` only `site.inputs` and `site.providers`. `api` wires its settings into the registry.
- `site` (VS-04): the site-load and elevation provider interfaces, the ASCE Hazard Tool and USGS adapters (the only code that knows those services), the stand-ins, the lookup and its limit, its settings, and `SiteInputs`, the derived values analyses read ([analysis.md](analysis.md) §2). It imports nothing from `project`, `api`, `dependencies`, or `ai`.
- `model`: schema, typed operations, candidate snapshots, validation.
- `assemblies` (VS-02b, [MODEL-006](../implementation/tasks/MODEL-006.md) §7): wall rules, keyed by `WallSystem.generation_rule_version` in their own registry, and the shared conformance comparison for walls and wall framing; the template's assembly definitions. It depends only on model types (and `timber`'s conformance value type), as `timber` does.
- `timber`: deterministic member generation and stable generation keys. Rules live in a registry keyed by `generation_rule_version`; each rule provides `generate` and `conformance`. Model validation reaches a rule only through the registry, `timber` depends only on model types, and the model module contains no rule logic. New rule versions are added by registration ([TIMBER-001](../implementation/tasks/TIMBER-001.md) §6, §10 item 5).
- `geometry`: derive 2D/3D render data from semantic snapshots; never mutate authoritative model.
- `dependencies`: preview impacted outputs, invalidate, schedule, and track artifact freshness.
- `estimating`: preliminary cost by category from the price table and the owner's overrides: materials and labor per line, allowances, contingency, low–high ranges, and a total only when nothing is missing ([EST-002](../implementation/tasks/EST-002.md); artifacts.md §8). It owns the price tables (`estimating/data/`, chosen by `HOMEDESIGN_ESTIMATING_TABLES`) and the price book's validation; and A1–A3 embodied carbon of the frame and walls from the carbon table and the owner's carbon book, with stored carbon beside it and never subtracted ([ENV-001](../implementation/tasks/ENV-001.md); artifacts.md §8B). It owns the carbon tables (the same folder and setting) and the carbon book's validation.
- `ai`: produces typed proposed operations; has no direct persistence access. The engine interface, the outcome and repair loop over `run_steps`, the context, the scripted engine and the Anthropic adapter, configuration, and limits are specified in [ai-proposals.md](ai-proposals.md) (§1–§6, [AI-001](../implementation/tasks/AI-001.md)). It imports nothing from `project`, `api`, or `dependencies`.

No module may write another module's private tables. Cross-module communication uses typed calls or durable events; one application-level command handler owns transactions.

## 2. Command envelope

```json
{
  "command_id": "b8f9d645-5a10-4eb5-b2ca-38ce46e5d4aa",
  "project_id": "b9531a91-9f14-49b9-8b1e-7eac1960c770",
  "base_revision_id": "ab4c88f3-f5e9-47dd-8ee0-4c7a19a0b6cf",
  "type": "SetFootprintDimensions",
  "args": {"width_m": 13, "depth_m": 9}
}
```

**Creation envelope:** `CreateReferenceProject` has no project or base revision yet, so it uses `{"command_id": "<uuid>", "type": "CreateReferenceProject", "args": {}}`, sent to `POST /api/v1/projects`. The server assigns the project ID (random UUIDv4, stored with the idempotency record, [D041](../product/decisions/D041-deterministic-id-minting.md)). The initial snapshot is built from Reference House 001 v3 ([D055](../product/decisions/D055-pre-release-schema-replacement.md), [D072](../product/decisions/D072-reference-house-001-v3-design-intent.md)):

- Non-generated records (now including the wall system, the two assembly definitions, their sections and materials, and the 20 openings) are copied with new IDs minted from creation key `"template/" + fixture record ID`, and every reference is rewritten to use them.
- All members and connections are then generated by `vs02-frame-1`, and walls and wall framing by `vs02b-walls-1`, with IDs minted from `"generation/" + generation_key` (D041; [CONN-001](../implementation/tasks/CONN-001.md) §5.2). Openings' `wall_id` values name the generated walls, whose IDs follow from their keys ([MODEL-006](../implementation/tasks/MODEL-006.md) §9.2).
- `parent_revision_id` is `null`.
- The fixture stores exact generator output ([TIMBER-002](../implementation/tasks/TIMBER-002.md) §7), so the result equals the fixture exactly; only IDs and revision metadata differ, and the opening-ID token inside opening framing keys ([D080](../product/decisions/D080-vs02b-wall-key-formats.md)).

Approved from [MODEL-003](../implementation/tasks/MODEL-003.md) §10, item 9.

Actor identity is derived from authenticated server context, not trusted from the client body. `command_id` is an idempotency key scoped to project and actor; for `CreateReferenceProject`, which has no project yet, it is scoped to the actor. Only commits that succeed (a new revision or a no-op) reserve a `command_id`. A rejected attempt is audited but does not block a retry under the same ID ([MODEL-004](../implementation/tasks/MODEL-004.md) §4.4). IDs a command creates (entities, revision, operation) are UUIDv5 values derived from the project, actor, `command_id`, and a per-record creation key, so a preview reports exactly the IDs its commit will create ([D041](../product/decisions/D041-deterministic-id-minting.md)). A repeated key with a different payload (compared in canonical form, [D029](../product/decisions/D029-canonical-json-rfc8785.md)) returns `IDEMPOTENCY_CONFLICT`.

Command set ([D043](../product/decisions/D043-vs01-command-set.md), amended by [D057](../product/decisions/D057-vs02-frame-command-roof-classification.md)); arguments are strict, with all listed keys required and unknown keys rejected:

| `type` | `args` |
|---|---|
| `CreateReferenceProject` | `{}` |
| `SetFootprintDimensions` | `{width_m, depth_m}` |
| `SetStoryHeights` (formerly `SetLevelElevations`) | `{story_heights_m: [h0, h1]}`: sets L0 story height, L1 elevation (= h0), and L1 story height |
| `SetGableRoofParameters` | `{pitch_rad, eave_overhang_m}` |
| `SetFrameParameters` | `{joist_spacing_m, purlins_per_slope, knee_brace_leg_m, knee_braces_level_1, knee_braces_eave}`, all required: replaces `FrameSystem.parameters` and regenerates members ([building-model.md §3.3](building-model.md#33-version-2-records)). Each `args.<field>` links to `parameters.<field>` in `related_paths` (§7.1) |
| `SetMemberSection` | `{role, section_id}`, with `role` any of the seven version 2 roles (`RAFTER` is `INVALID_ENUM`): changes one role's section default in `FrameSystem.member_defaults` and regenerates that role; never a single member ([D040](../product/decisions/D040-setmembersection-role-default.md)) |
| `SetTimberGrid` | `{x_lines: [GridLineArg], y_lines: [GridLineArg]}`: replaces both axes' lines (§2.1) |
| `SetConnectionType` | `{junction_class, connection_type}`, both required: sets `FrameSystem.connection_defaults[junction_class]` and regenerates connections; members are unchanged, and every connection of the class keeps its ID ([D059](../product/decisions/D059-vs02-junction-rules-connection-type-command.md), [CONN-001](../implementation/tasks/CONN-001.md) §8). A missing, unknown, or non-object argument is `MISSING_FIELD`, `UNKNOWN_FIELD`, or `WRONG_TYPE`; a class or type outside the catalog, of any JSON type, is `INVALID_ENUM` at its argument (stage 1). A type the D054 catalog does not allow for the class is `UNSUPPORTED_VALUE` at `connection_defaults["<class>"]`, with `args.connection_type` in `related_paths` (stage 4). The current type is a no-op (D045), and a class with no connections is accepted |
| `AddSection` | `{nominal_label, actual_width_m, actual_depth_m}`: adds a rectangular `Section` to the project catalog ([D038](../product/decisions/D038-field-presence-catalog-records.md)). Its ID is minted with creation key `"section"` ([D041](../product/decisions/D041-deterministic-id-minting.md)). It changes no members; use `SetMemberSection` to apply it. Dimensions must be greater than zero (stage 3). The label must be unique within the project; a duplicate is `DUPLICATE_SECTION_LABEL` with `args.nominal_label` in `related_paths` ([D049](../product/decisions/D049-unique-section-labels.md)) |
| `UndoToRevision` | `{target_revision_id}`: a new revision whose content equals the target revision's, with the current head as parent; restores original IDs; redo targets a later revision ([D044](../product/decisions/D044-undo-to-revision.md)) |

**VS-02b ([MODEL-006](../implementation/tasks/MODEL-006.md) §8, approved as §13 item 11):** version 3 adds four commands, with strict arguments as above:

- `SetWallAssembly {assembly_definition_id}`: sets `WallSystem.default_assembly_definition_id` and regenerates walls and wall framing; members and connections are unchanged. A missing or wrong-kind ID is `DANGLING_REFERENCE` or `WRONG_REFERENCE_KIND` at `args.assembly_definition_id`; the current value is a no-op ([D068](../product/decisions/D068-vs02b-wall-assembly-choice.md)).
- `AddOpening {wall_id, opening_kind, width_m, height_m, sill_height_m, offset_m}`: adds an `Opening`, ID minted with creation key `"opening"` (D041), and regenerates its wall's framing.
- `SetOpening {opening_id, width_m, height_m, sill_height_m, offset_m}`: replaces one opening's dimensions and position within its wall; its kind and wall do not change. The current values are a no-op.
- `RemoveOpening {opening_id}`: removes the opening and its framing.
- An unknown or wrong-kind `wall_id` or `opening_id` is `DANGLING_REFERENCE` or `WRONG_REFERENCE_KIND` at its argument (stage 2); a bad `opening_kind` is `INVALID_ENUM` (stage 1). `SetWallAssembly` is consequential; the three opening commands are routine and commit without a preview ([dependencies.md §4.1](dependencies.md#41-classification-table-vs04-change-classes-1)).

Each opening argument links to the field it sets (§7.1). Fit errors from any command name the opening's field, with the edited field and its argument in `related_paths` ([D069](../product/decisions/D069-vs02b-openings.md), [D076](../product/decisions/D076-vs02b-framed-opening-geometry.md)). Every regenerating command also regenerates walls and wall framing, and an opening whose wall is removed is removed with it.

**VS-03 ([MODEL-007](../implementation/tasks/MODEL-007.md) §5, approved as §13 items 4–7 and 11):** `ApplyProposal {proposal_id}` applies a stored proposal's steps as one command ([D092](../product/decisions/D092-vs03-applying-a-proposal.md)):

- **Envelope:** strict `{proposal_id}`; `base_revision_id` must be the head and the proposal's base revision. The token binds `proposal_id`, which names immutable steps ([D093](../product/decisions/D093-vs03-proposal-records.md)).
- **Steps:** a stored step is `{type, args}` of one of the 12 editing commands (not `CreateReferenceProject`, `UndoToRevision`, or `ApplyProposal`), 1 to 20 of them (`PROPOSAL_MAX_STEPS`). The step type is `ProposalStep` in `backend/src/homedesign/model/commands/envelope.py`, shared with `AI-001` and `API-002`. A UUID argument (`section_id`, `assembly_definition_id`, `wall_id`, `opening_id`) may be the step reference `{"created_by_step": j}`, the record an earlier `AddSection` or `AddOpening` step created ([D101](../product/decisions/D101-vs03-step-references.md)). Grid line IDs are not records, so a step may name a line an earlier step added.
- **Running:** step `k` runs on the previous step's candidate with an envelope the server builds: `command_id` = `mint("proposal-step", project_id, actor_id, <ApplyProposal command_id>, str(k))` ([D041](../product/decisions/D041-deterministic-id-minting.md)), `base_revision_id` = that candidate's revision. A step reference is replaced, before the step is parsed, by the ID step `j` minted for its record (creation key `"section"` or `"opening"`), and the step is then validated exactly as if sent alone. The final candidate's `revision_id` and the operation ID are minted from the `ApplyProposal` command, with the base as parent. The result is one candidate, one revision, and one operation, or a rejection naming the failing step (§7.1). The same function, `run_steps`, decides whether a list of steps is valid for `AI-001`.
- **Errors before any step runs**, in this order: an unknown proposal, or one of another project, is `DANGLING_REFERENCE` at `args.proposal_id`; a proposal that is not open is `PROPOSAL_NOT_OPEN` there; a proposal whose base is not the command's base is `REVISION_CONFLICT` with no details; fewer than 1 or more than 20 steps is `PROPOSAL_STEP_COUNT` at `steps`; then the first step that does not parse as a `ProposalStep` (`PROPOSAL_STEP_NOT_ALLOWED` or `INVALID_ENUM` at `steps[k].type`, stage 1 codes at its arguments) or whose step reference does not name an earlier creating step (`INVALID_STEP_REFERENCE`).
- **Reading the steps:** the service reads the proposal through a step source (`ProposalSource` in `backend/src/homedesign/project/proposals.py`) inside the preview transaction and, at commit, under the project's row lock after the idempotency check, as it loads an undo target ([D099](../product/decisions/D099-vs03-proposal-step-source.md)). The application configures the store-backed source over the proposal records ([API-002](../implementation/tasks/API-002.md); [ai-proposals.md](ai-proposals.md) §7), so an unknown proposal, or another project's, is `DANGLING_REFERENCE`. After the revision is written, the commit appends the proposal's `applied` event in the same transaction, and the operation names the proposal (`operations.proposal_id`).

**VS-04 ([ALT-001](../implementation/tasks/ALT-001.md) §7, approved as §17 item 11):** `ApplyAlternative {alternative_id, version}` applies a stored alternative's steps as one command, after a confirmed preview, only on its base ([D138](../product/decisions/D138-vs04-alternatives-as-change-sets.md)). It reuses `ApplyProposal`'s step runner (`run_steps`), with two differences: each step's `command_id` is minted from the alternative (`mint("proposal-step", project_id, <alternative's actor>, mint("alternative-steps", project_id, <alternative's actor>, alternative_id, null), str(k))`), so the records an alternative creates have the same IDs in the editor, the comparison, and the chosen revision ([alternatives.md](alternatives.md) §3); and its checks, in order, are: an unknown alternative, or another project's, is `DANGLING_REFERENCE` at `args.alternative_id`; a chosen or discarded one is `ALTERNATIVE_NOT_OPEN` there; a base that is not the command's base is `REVISION_CONFLICT` with no details; a `version` that is not the latest is the top-level `ALTERNATIVE_VERSION_CONFLICT` (409) at `args.version`; then `run_steps`'s checks (so an empty alternative is `PROPOSAL_STEP_COUNT`). The service reads the alternative through `StoreAlternativeSource` as it reads a proposal; the commit appends its `chosen` event in the same transaction, after the revision, and every attempt that finds it names it in `operations.alternative_id`. A no-op commits as a no-op with no event. Warnings: `PRELIMINARY_UNVERIFIED`, plus `AI_GENERATED_UNVERIFIED` for an alternative kept from a proposal.

Commands use full typed arguments, not generic JSON patch paths. The envelopes' JSON Schema is exported to [`schemas/commands.v1.schema.json`](schemas/commands.v1.schema.json) (D028).

### 2.1 `SetTimberGrid` arguments

The command sends the complete list of lines for both axes ([D042](../product/decisions/D042-stable-grid-line-ids.md); approved from [MODEL-003](../implementation/tasks/MODEL-003.md) §10, item 2). Each `GridLineArg` is one of two forms:

- `{"id": "x2", "fraction": 0.5}` keeps existing line `x2` (it may move);
- `{"fraction": 0.5}` adds a new line.

Rules:

- **Removal:** base lines that are not listed are removed.
- **Order:** entries must be strictly ascending by `fraction`. They are validated, not re-sorted (D030).
- **New line IDs:** new lines are numbered in argument order. On each axis, numbering starts at one more than the largest number among the base grid's lines and the listed existing lines (D042).
- **Errors:**
  - an `id` that is not a base line on that axis is `DANGLING_REFERENCE` at `args.x_lines[k].id`;
  - an `id` listed twice is `DUPLICATE_LINE_ID`;
  - endpoints (0 and 1), station counts, and bay lengths are checked on the candidate snapshot (D032, D035).

## 3. Preview contract

`POST /api/v1/projects/{project_id}/commands/preview`

Request: command envelope. Response (illustrative; result contract approved from [MODEL-003](../implementation/tasks/MODEL-003.md) §10, item 5):

```json
{
  "preview_token": "<opaque signed string, D047>",
  "base_revision_id": "ab4c88f3-f5e9-47dd-8ee0-4c7a19a0b6cf",
  "revision_id": "<minted per D041; the revision the commit will create>",
  "command_hash": "sha256:...",
  "classification": "consequential",
  "classification_version": "vs01-change-classes-1",
  "confirmation_required": true,
  "is_noop": false,
  "changes": [
    {"entity_kind": "Footprint", "entity_id": "9ba359f1-6354-5019-9b3f-d15f8e53523b", "field": "width_m", "before": 10.9728, "after": 12.192}
  ],
  "members": {
    "added": [],
    "removed": [],
    "updated": ["2354313a-7ce0-556f-afd4-e80ebe664ef9", "..."]
  },
  "connections": {
    "added": [{"id": "...", "generation_key": "connection/joist-beam/frame/axis-x/y0/x0-x1/plane-L1/beam/frame/axis-y/x0-x1/j6/y0-y1/plane-L1/joist"}, "..."],
    "removed": [],
    "updated": ["..."]
  },
  "impacted_artifacts": ["mesh3d", "plan2d", "preliminary_estimate", "timber_schedule"],
  "warnings": [
    {"code": "PRELIMINARY_UNVERIFIED", "message": "Framing and estimates are preliminary. Structural adequacy has not been assessed."}
  ],
  "steps": null,
  "expires_at": "2026-11-14T18:00:00Z"
}
```

- **`changes`** lists field-level changes to records other than timber members, as `{entity_kind, entity_id, field, before, after}`.
  - `field` uses [D036](../product/decisions/D036-error-path-syntax.md) path syntax, relative to the record.
  - `before` and `after` are whole JSON values; for example, the full `x_lines` array.
  - Records added or removed by a command appear with `before` or `after` set to `null` and `field` set to `""`.
  - Entries are sorted by `(entity_kind, entity_id, field)`.
- **`members`** lists timber members:
  - `added` and `removed` are `{id, generation_key}` entries sorted by `generation_key`;
  - `updated` lists IDs of members whose geometry, section, or material changed, sorted by ID.
  - Added IDs are exactly the IDs the commit will create ([D041](../product/decisions/D041-deterministic-id-minting.md)).
- **`connections`** ([CONN-001](../implementation/tasks/CONN-001.md) §7.2) lists connections with the same shape and ordering as `members`: `added` and `removed` are `{id, generation_key}` entries sorted by `generation_key`, and `updated` lists the IDs of surviving connections whose record changed, sorted by ID. Connection records are not listed in `changes`; the frame's `connection_ids` and `connection_defaults` are. A no-op has empty lists.
- **`walls`** and **`wall_framing`** (VS-02b, [MODEL-006](../implementation/tasks/MODEL-006.md) §8.6) list walls and wall framing pieces with the same shape and ordering as `members`. Neither kind appears in `changes`. Openings are authored records, so they appear in `changes`; an opening removed with its wall has `after: null`.
- **`impacted_artifacts`** ([D056](../product/decisions/D056-dependency-selectors.md), [DEP-001](../implementation/tasks/DEP-001.md) §6, §9.1) lists **exactly** the artifact types whose input fingerprints differ between base and candidate, which are exactly the types whose payload for the new revision will differ (AC2-04). The others are reused unchanged for the new revision.
  - Items are artifact type keys (`plan2d`, `mesh3d`, `timber_schedule`, `assembly_schedule`, `preliminary_estimate`), unique and sorted in code-unit order. The list may be empty: a no-op impacts nothing, and so do, on Reference House 001 v2, `AddSection` and `SetConnectionType` for a junction class with no connections (which still need confirmation).
  - The example above is a width change, which impacts every type (all five since VS-02b; the example predates `assembly_schedule`).
  - **VS-02b ([ART-003](../implementation/tasks/ART-003.md) §8.2):** `assembly_schedule` is the fifth type, and the commit response's `artifact_statuses` reports all five.
  - Fingerprints hash each artifact's selection ([artifacts.md §2.3](artifacts.md#23-fingerprint)). Both sides use the project's current external inputs, so a price book never makes an artifact impacted.
- **`is_noop`** is `true` when the candidate's `building` and `entities` equal the base's (canonical comparison). In that case `changes` and the `members` and `connections` lists are empty, `revision_id` is `null`, and committing creates no revision ([D045](../product/decisions/D045-no-op-commits.md)).
- **`warnings`** are `{code, message}` objects and always include `PRELIMINARY_UNVERIFIED`.
- **`classification`** comes from the versioned table in [dependencies.md §4.1](dependencies.md#41-classification-table-vs04-change-classes-1), and `classification_version` names that table.
- **`confirmation_required`** is `true` exactly when `classification` is `consequential` ([dependencies.md](dependencies.md) §4) and `is_noop` is `false`.
- **`steps`** (VS-03, [MODEL-007](../implementation/tasks/MODEL-007.md) §6) is present in every preview and `null` except for `ApplyProposal`, where it lists the steps in order as `{type, args, classification, is_noop}`, with `args` as stored (step references unresolved; the IDs they resolve to appear in the diffs) and each step's own class and no-op flag. For `ApplyProposal`, `changes` and the generated diffs compare the base with the final candidate (a record added and removed inside the proposal is not listed), `impacted_artifacts` is exact over the whole proposal, `classification` is `consequential`, and `warnings` adds `AI_GENERATED_UNVERIFIED` ("This proposal was written by an AI. Its explanation has not been checked; the listed changes are what the server computed.").

The preview does not modify project head or create a revision. `command_hash` is SHA-256 over the RFC 8785 canonical serialization ([D029](../product/decisions/D029-canonical-json-rfc8785.md)) of the command envelope, which includes the base revision. `preview_token` and `expires_at` are server-issued, not client-chosen. The token is an HMAC-SHA-256 signature over the canonical `{project_id, actor_id, base_revision_id, command_hash, expires_at}`, valid for 15 minutes, and nothing is stored when it is issued ([D047](../product/decisions/D047-stateless-preview-tokens.md)).

## 4. Commit contract

`POST /api/v1/projects/{project_id}/commands/commit`

Body: `{ "command": <command envelope>, "preview_token": "..." }`. The token is required for consequential commands that are not no-ops; routine commands and no-ops may omit it ([D047](../product/decisions/D047-stateless-preview-tokens.md), [dependencies.md §4.1](dependencies.md#41-classification-table-vs04-change-classes-1)). Errors: a missing token where one is required is `PREVIEW_REQUIRED` (428); a token that does not verify or does not match the commit's project, actor, base revision, or `command_hash` is `PREVIEW_INVALID` (409); an expired token is `PREVIEW_EXPIRED` (409). Server revalidates all preconditions and commits atomically.

Commit runs in one transaction ([MODEL-004](../implementation/tasks/MODEL-004.md) §4.3, approved as §10 item 1):

1. Lock the project.
2. Check idempotency.
3. Check that `base_revision_id` is the head (`REVISION_CONFLICT` otherwise).
4. Re-run the command, which deterministically yields the preview's IDs and diff.
5. Check the preview requirement: a consequential command needs a preview; a routine command or a no-op does not.
6. Persist the revision and operation, and advance the head.

Responses:

- **New revision:** HTTP 201 with `{ "revision_id", "parent_revision_id", "operation_id", "sequence", "is_noop": false, "artifact_statuses" }`. `sequence` numbers revisions within the project from 1. Until the artifact tasks exist, `artifact_statuses` reports every VS-01 artifact type as `MISSING` (never computed, [artifacts.md](artifacts.md) §2.1).
- **Idempotent retry** (same `command_id` and `command_hash`): HTTP **200** with the original result body plus `"replayed": true`; nothing is written.
- **Creation:** `POST /api/v1/projects` follows the same rules: 201 when created, 200 on retry.
- A successful commit does **not** imply all derived artifacts are ready.

A no-op commit creates no revision: it returns HTTP 200 with `revision_id` equal to the current head, `is_noop: true`, and unchanged artifact statuses. The operation log still records the attempt ([D045](../product/decisions/D045-no-op-commits.md)).

## 5. Routes

All routes are under `/api/v1` and require authentication ([API-001](../implementation/tasks/API-001.md) §4, approved as §11 item 2). A path that matches no route returns 404 `NOT_FOUND` before authentication; this reveals only the route table, which the OpenAPI document already publishes, never whether a project exists (API-001 §13, item 3):

| Method and path | Purpose | Success |
|---|---|---|
| `POST /api/v1/projects` | Create reference project (creation envelope, §2) | 201; 200 for an idempotent retry (`"replayed": true`) |
| `GET /api/v1/projects` | The caller's own projects, newest first: `{projects: [{project_id, head_revision_id, head_sequence, created_at}]}` ([UI-001](../implementation/tasks/UI-001.md) §8.1, approved as §11 item 8) | 200 |
| `GET /api/v1/projects/{id}` | Metadata, head revision, and the caller's `permissions` (`["read", "write"]` for the owner in VS-01) | 200 |
| `POST /api/v1/projects/{id}/commands/preview` | Preview a command (§3) | 200 |
| `POST /api/v1/projects/{id}/commands/commit` | Commit `{command, preview_token?}` (§4) | 201 new revision; 200 no-op or retry |
| `GET /api/v1/projects/{id}/revisions` | Ordered revision history | 200 `{revisions: [...]}` |
| `GET /api/v1/projects/{id}/revisions/{rev}` | Immutable semantic snapshot | 200 |
| `GET /api/v1/projects/{id}/artifacts?revision_id=...` | Artifact status manifest (head when omitted) | 200 |
| `GET /api/v1/projects/{id}/artifacts/{type}?revision_id=...` | Derived 2D, 3D, schedule, or estimate | see below |
| `PUT /api/v1/projects/{id}/price-book` | Set a new price-book version: the owner's overrides, body `PriceBook` in `format` 2 (rows with optional material and labor ranges, allowances entered or excluded, a contingency, `labor_excluded`); a VS-01 book (no `format`) is refused with 422 ([artifacts.md §8.2](artifacts.md#82-price-book-the-owners-overrides); EST-002 §7.3) | 201 `{price_book_id, version, set_at}` |
| `GET /api/v1/projects/{id}/price-book` | Current price book, as stored: `format` 2, or a stored VS-01 book (`LegacyPriceBook`, read as material prices, D162) | 200 `{price_book: {...} \| null}` |
| `PUT /api/v1/projects/{id}/carbon-book` | Set a new carbon-book version: the owner's carbon factors, body `CarbonBook` in `format` 1 (rows per material name and per connection type, each with optional `fossil` and `biogenic` ranges in grams CO2e per unit); not a command, no revision; only `embodied_carbon` becomes `STALE` ([artifacts.md §8B](artifacts.md#8b-embodied_carbon-payload-vs-04); ENV-001 §8, D167) | 201 `{carbon_book_id, version, set_at}` |
| `GET /api/v1/projects/{id}/carbon-book` | Current carbon book, as stored | 200 `{carbon_book: {...} \| null}` |
| `POST /api/v1/projects/{id}/proposals` | Ask the AI for a proposal `{request_key, request_text, follows_proposal_id?}` (VS-03) | 201 the record, whatever its outcome; 200 for a retry (`"replayed": true`) |
| `GET /api/v1/projects/{id}/proposals?limit=&before=` | Proposal summaries, newest first | 200 `{proposals: [...], next_before}` |
| `GET /api/v1/projects/{id}/proposals/{pid}` | A proposal record with its derived status | 200 |
| `POST /api/v1/projects/{id}/proposals/{pid}/reject` | Reject an open proposal (`{}`) | 200 the record |
| `GET /api/v1/projects/{id}/proposals/{pid}/views?command_id=` | The candidate's `plan2d` and `mesh3d`, not stored | 200 |
| `GET /api/v1/ai` | Whether the AI is available, its engine, provider, model, and limit (no project) | 200 |
| `PUT /api/v1/projects/{id}/site` | Set or replace the project's private site `{latitude, longitude}`, looking up its snow load and elevation once (VS-04) | 200 `{site, looked_up}` |
| `GET /api/v1/projects/{id}/site` | The project's private site | 200 `{site: {...} \| null}` |
| `DELETE /api/v1/projects/{id}/site` | Delete the site and its results (repeatable) | 204 |
| `GET /api/v1/site-lookup` | Which services the site lookup uses, for the disclosure, and its limit (no project) | 200 |
| `POST /api/v1/projects/{id}/alternatives` | Create an alternative `{request_key, label?, origin}`: empty, ready-made, or kept from an open proposal (VS-04) | 201 the record; 200 a retry |
| `GET /api/v1/projects/{id}/alternatives?limit=&before=` | Alternative summaries, newest first, every status | 200 `{alternatives, next_before}` |
| `GET /api/v1/projects/{id}/alternatives/ready-made` | The ready-made switches that change the head, with their steps | 200 `{base_revision_id, offers}` |
| `GET /api/v1/projects/{id}/alternatives/{aid}?version=` | The record with one version's steps | 200 |
| `POST …/alternatives/{aid}/steps/preview` | Preview `{version, step}` on the alternative's candidate; no token | 200 |
| `POST …/alternatives/{aid}/steps` | Append `{request_key, version, step}` | 201; 200 a retry |
| `POST …/alternatives/{aid}/steps/remove-last` | `{request_key, version}` (D170) | 201; 200 a retry |
| `POST …/alternatives/{aid}/discard` | `{}` | 200 |
| `POST …/alternatives/{aid}/recreate` | `{request_key, label?}`, all or nothing (D171) | 201; 200 a retry |
| `GET …/alternatives/{aid}/snapshot`, `/views`, `/artifacts/{type}` `?version=` | The candidate's snapshot, `plan2d` and `mesh3d`, or one artifact; not stored | 200 |
| `GET /api/v1/projects/{id}/comparison?alternatives=` | The current design beside up to three open alternatives (D139) | 200 |
| `PUT` / `GET /api/v1/projects/{id}/targets` | The owner's targets (D141), versioned; not a command | 201 / 200 |
| `GET /api/v1/projects/{id}/data-readiness?revision_id=` | What the revision's figures still lack (D172) | 200 |

The OpenAPI document is served at `/openapi.json`, outside `/api/v1`, and committed as [`schemas/openapi.v1.json`](schemas/openapi.v1.json). `GET …/revisions/{rev}` returns the snapshot's canonical bytes (D029, D030).

The connection catalog (D054) is not served by any route. It is committed as [`schemas/connection-catalog.json`](schemas/connection-catalog.json), generated from `backend/src/homedesign/model/connections.py` with the other exports (`homedesign.model.schema_export`): the catalog version, each junction class's default and alternative type, and each type's family and description. The frontend turns it into `src/api/connectionCatalog.ts` with `npm run generate:api`; both drift checks fail when it is stale ([D062](../product/decisions/D062-vs02-browser-connections.md), UI-003 §10). It only limits what the browser offers; the server still validates every command (D028).

The proposal routes, their bodies, statuses, and errors are specified in [ai-proposals.md](ai-proposals.md) §7–§11 ([API-002](../implementation/tasks/API-002.md)). A proposal is previewed and applied with the existing preview and commit routes and `ApplyProposal` (§2). `GET …/revisions` gives each revision's `proposal_id` (null unless an `ApplyProposal` committed it).

The alternative, comparison, targets, and data readiness routes, their bodies, statuses, and errors are specified in [alternatives.md](alternatives.md) ([ALT-001](../implementation/tasks/ALT-001.md)). An alternative is chosen with the existing preview and commit routes and `ApplyAlternative` (§2). `GET …/revisions` gives each revision's `alternative_id` (null unless an `ApplyAlternative` committed it). None of these routes returns 503.

The site routes, their bodies, results, statuses, and errors are specified in [analysis.md](analysis.md) §2 ([SITE-001](../implementation/tasks/SITE-001.md)). They are not commands: setting, replacing, or deleting the site creates no revision, operation, or artifact. A failed lookup is a stored `not_available` result, so the site routes never return 503.

Artifact envelopes and payloads are specified in [artifacts.md](artifacts.md) (D027). `{type}` is one of `plan2d`, `mesh3d`, `timber_schedule`, `preliminary_estimate`.

**Artifact statuses:**
- `CURRENT`, `UNAVAILABLE`, and `FAILED` return 200 with the envelope. `FAILED` carries `error`.
- `MISSING` returns 202 without payload. In VS-01 this happens only for a type with no registered derivation, because reading an artifact derives it when missing or stale.
- An unknown type or revision returns 404.
- The artifact routes never return 503: they have no external dependency that can be unavailable. Since VS-03, only the proposal create route returns 503, `AI_UNAVAILABLE`, when no AI engine is configured, the provider fails, or its deadline passes ([D095](../product/decisions/D095-vs03-ai-engine.md), [D111](../product/decisions/D111-vs03-ai-unavailable-create-only.md)).

Stale data is never served as current. Browser 2D/3D views must consume derived data tagged to the same revision.

## 6. Typed module-level interfaces (Python-like pseudocode)

```python
class ModelService(Protocol):
    def validate(self, snapshot: BuildingSnapshot) -> ValidationResult: ...
    def propose(self, snapshot: BuildingSnapshot, command: ModelCommand) -> CandidateChange: ...

class GeneratedMember(Protocol):
    generation_key: str
    member_role: str
    start_m: tuple[float, float, float]
    end_m: tuple[float, float, float]
    section_id: UUID
    material_id: UUID

class TimberGenerator(Protocol):
    # Defined only for snapshots passing validation stages 1-4. Returns members without IDs,
    # sorted by generation_key (code-unit order). MODEL-003 assigns IDs: it reuses the base's
    # ID for a surviving key and mints new IDs per D041. (TIMBER-001 §10, item 1.)
    def generate(self, snapshot: BuildingSnapshot) -> tuple[GeneratedMember, ...]: ...

class DependencyService(Protocol):
    # DEP-001 §6: the artifact types whose selection fingerprints differ, sorted; possibly empty.
    def impact(self, base: BuildingSnapshot, candidate: BuildingSnapshot) -> list[ArtifactType]: ...
    # DEP-001 §7: reuse unchanged artifacts from any revision of the project; derive the rest.
    def derive_revision(self, revision_id: UUID) -> dict[ArtifactType, ArtifactStatus]: ...

class GeometryAdapter(Protocol):
    def derive_plan(self, snapshot: BuildingSnapshot) -> Artifact: ...
    def derive_mesh(self, snapshot: BuildingSnapshot) -> Artifact: ...

class ScheduleService(Protocol):
    def timber_schedule(self, inventory: MemberInventory) -> Artifact: ...
```

Interfaces are illustrative. Schema definition is confirmed by [D028](../product/decisions/D028-pydantic-authoritative-schema.md): Pydantic models are authoritative, JSON Schema for the snapshot is exported and committed, and the OpenAPI generated from the same models produces the TypeScript clients. Cross-record and domain validation runs only on the server; the frontend does not duplicate it.

## 7. Error contract

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Footprint width must be greater than zero",
    "details": [{"path":"args.width_m", "code":"OUT_OF_RANGE", "value":-1}],
    "request_id": "..."
  }
}
```

Stable codes: `VALIDATION_FAILED` (422), `UNSUPPORTED_CONFIGURATION` (422), `UNAUTHORIZED` (401), `FORBIDDEN` (403), `NOT_FOUND` (404), `METHOD_NOT_ALLOWED` (405, a known path with an unsupported method; the response carries `Allow`; API-001 §13, item 1), `REVISION_CONFLICT` (409), `IDEMPOTENCY_CONFLICT` (409), `PREVIEW_EXPIRED` (409), `PREVIEW_INVALID` (409), `PREVIEW_REQUIRED` (428) ([D047](../product/decisions/D047-stateless-preview-tokens.md)), `AI_RATE_LIMITED` (429 with `Retry-After`, the proposal create route; [D104](../product/decisions/D104-vs03-request-limit-counts-requests.md)), `AI_UNAVAILABLE` (503, the proposal create route; [D111](../product/decisions/D111-vs03-ai-unavailable-create-only.md)), `SITE_LOOKUP_LIMITED` (429 with `Retry-After`, the site set route; nothing is stored; [D145](../product/decisions/D145-vs04-site-lookup-limit.md)), `ALTERNATIVE_VERSION_CONFLICT` (409, a `version` that is not an alternative's latest; [ALT-001](../implementation/tasks/ALT-001.md) §11), `DERIVATION_FAILED` (500/503 as appropriate), `INTERNAL` (500, any unexpected server error). No internal stack traces in API responses.

**HTTP request handling** ([API-001](../implementation/tasks/API-001.md) §5, approved as §11 item 3):

- **Strict bodies:** JSON request bodies are parsed with the same strict parser as snapshots (MODEL-001 §5.1), not a framework default. Duplicate keys, `NaN`/`Infinity`, lone surrogates, U+0000 in any string or object key, and oversized or overly deep bodies return 422 `VALIDATION_FAILED`, with `MALFORMED_JSON`, `DUPLICATE_KEY`, `NON_FINITE_NUMBER`, `INVALID_CHARACTER`, or `PAYLOAD_LIMIT_EXCEEDED`. U+0000 is valid JSON, but PostgreSQL cannot store it, so it is refused in every body ([D113](../product/decisions/D113-refuse-u0000-in-json-text.md), [D114](../product/decisions/D114-invalid-character-detail-code.md)). These checks run after authentication and authorization (401, 404) and before any service call: no engine call, no request counted against the AI limit, no record, and no audit row. A body that is not `application/json` returns 415 with top-level `VALIDATION_FAILED` and one detail `{path: "", code: "MALFORMED_JSON"}` (API-001 §13, item 2).
- **Request IDs:** every response carries `X-Request-ID`. It is generated by the server and never taken from the client, and error bodies repeat it as `request_id`.
- **Unexpected errors:** an unexpected error, including a stored revision whose fingerprint no longer matches, returns 500 `INTERNAL` without internals. It is logged with its request ID and no project content.

Detail `code` values for model validation are cataloged in [building-model.md §6.1](building-model.md#61-detail-codes); each belongs to one validation stage, which determines whether the top-level code is `VALIDATION_FAILED` or `UNSUPPORTED_CONFIGURATION` ([D035](../product/decisions/D035-validation-stages-detail-codes.md)).

Detail `path` syntax ([D036](../product/decisions/D036-error-path-syntax.md)): paths start at the root of the validated document (`""` is the whole document). Fields are joined with `.` (`args.width_m`, `building.footprint_id`), and keys that are not identifiers use `["…"]`. Snapshot entities are addressed by ID (`entities[<id>].width_m`), or by position (`entities[#12]`) when the ID is missing, malformed, or duplicated. Other arrays use zero-based indexes (`x_lines[2].fraction`).

A detail may include an optional `related_paths` array listing other fields that contribute to the issue, such as the footprint width behind a bay-length violation. Entries are unique, sorted, and never repeat `path`, and the array is left out when empty ([D037](../product/decisions/D037-error-related-paths.md)). Each detail is `{"path", "code", "value"?, "related_paths"?}`; `message` text on the envelope is human-readable and not part of the contract.

### 7.1 Command errors

Approved from [MODEL-003](../implementation/tasks/MODEL-003.md) §10, item 8. These rules apply to preview and commit.

| Situation | Top-level code | Detail paths |
|---|---|---|
| `base_revision_id` differs from the base snapshot's revision | `REVISION_CONFLICT` (409) | Checked first; nothing is computed; no detail issues |
| `project_id` differs from the base snapshot's project | `VALIDATION_FAILED` | `project_id`, detail code `DANGLING_REFERENCE` |
| Malformed envelope or arguments: unknown `type`, missing, unknown, or wrong-type argument | `VALIDATION_FAILED` (stage 1) | Envelope paths: `type`, `args.width_m`, `args.x_lines[2].fraction`. Processing stops |
| Argument references a missing or wrong-kind item: line ID, section, target revision | `VALIDATION_FAILED` (stage 2) | `args.…` paths (for example `args.section_id`, `args.x_lines[1].id`) |
| The candidate snapshot fails validation | Code of the first failing stage ([D035](../product/decisions/D035-validation-stages-detail-codes.md)) | Snapshot paths. When a failing field (`path` or any `related_paths` entry) was set directly by an argument, that argument's path is added to `related_paths` ([D037](../product/decisions/D037-error-related-paths.md)) |

- **Argument-to-field mapping:** each command defines which snapshot fields each argument sets, for example `args.width_m` → `Footprint.width_m`. A bay-length error after `SetFootprintDimensions {width_m: 23}` therefore has `path` = the grid's `x_lines`, and `related_paths` = [the footprint's `width_m`, `args.width_m`], so a UI can highlight the input the user just changed.
- **Codes:** command errors use the existing catalog (building-model.md §6.1) plus the top-level codes above. No command-specific detail codes exist in VS-01; VS-03 adds the four proposal codes of `ApplyProposal` (below); VS-04 adds the six alternative codes (`ALTERNATIVE_NOT_OPEN`, `ALTERNATIVE_NOT_OUT_OF_DATE`, `ALTERNATIVE_VERSION_CONFLICT`, `ALTERNATIVE_LIMIT`, `ALTERNATIVE_STEP_NOOP`, `READY_MADE_NOT_OFFERED`), all stage 2, used by `ApplyAlternative` and the alternative routes ([alternatives.md](alternatives.md) §9).
- **`ApplyProposal`** (VS-03, [MODEL-007](../implementation/tasks/MODEL-007.md) §7, [D100](../product/decisions/D100-vs03-proposal-step-error-paths.md)): a rejection names its failing step `k` (zero-based). The step's envelope paths are prefixed `steps[k].` (`steps[3].args.offset_m`, `steps[3].type`), also in `related_paths`; snapshot paths keep their D036 form and address that step's candidate; and every detail has `steps[k]` in its `path` or `related_paths`. The top-level code is the step's own. Checks on the whole proposal use `steps` (the step count) and `steps[k].type`. The proposal detail codes are the *VS-03* rows of building-model.md §6.1. Example: step 3 moves a window into a brace: `{path: "entities[<opening>].offset_m", code: "OPENING_CROSSES_BRACE", related_paths: [..., "steps[3]", "steps[3].args.offset_m"]}` under `UNSUPPORTED_CONFIGURATION`.

## 8. Concurrency, security, and compatibility

- Every read/write is project-scoped and authorization-checked on server. In VS-01 ([D050](../product/decisions/D050-vs01-authentication-authorization.md)):
  - **Authentication:** a pluggable authenticator; the development authenticator maps configured bearer tokens to actor UUIDs, and a missing or unknown token is 401 `UNAUTHORIZED`.
  - **Authorization:** only a project's creator may read or write it. Any other actor receives 404 `NOT_FOUND`, the same as a nonexistent project.
- Use optimistic concurrency on project head (D026). In VS-01, artifacts are derived synchronously after commit and recomputed on read, so there is no outbox or job queue ([dependencies.md §6](dependencies.md#6-incremental-recomputation), ART-001).
- Never accept arbitrary executable expressions, geometry scripts, or SQL from AI/client as commands.
- API version prefix `/api/v1`; model schema versions independent of API version.
- Schema changes require backward-compatible readers or explicit migrations, contract tests, and fixture upgrades. **Pre-release exception ([D055](../product/decisions/D055-pre-release-schema-replacement.md)):** until the first release, a new schema or generation rule replaces the old one. Older snapshots are rejected with `UNSUPPORTED_SCHEMA_VERSION`, and fixtures and golden records are regenerated as reviewed diffs.
- An audit record is appended for **every commit attempt**: actor, command, `command_hash`, base revision, result (`committed`, `noop`, or `rejected`), top-level error code if rejected, new revision if any, classification and its version, the applied proposal (`proposal_id`, VS-03), and timestamp. Audit rows are never updated or deleted. Routine logs carry no snapshot content ([MODEL-004](../implementation/tasks/MODEL-004.md) §4.5).
- **The private site** (VS-04, [D131](../product/decisions/D131-vs04-private-site.md)) is owner-only, like the project, and outside the model and the audit trail: one replaceable, deletable row per project (`sites`), with no history. Its coordinates appear only in the site routes' bodies, that table, and the requests to the two lookup services; never in a snapshot, revision, operation, artifact, log line, error, or the AI's context ([analysis.md](analysis.md) §2.8). Deleting it removes the row; PostgreSQL keeps the bytes until vacuum, and the write-ahead log and backups keep them under the hosting's retention (open question 8).
- **The project's audit trail** is `operations` plus `proposals` plus `proposal_events` ([D112](../product/decisions/D112-vs03-audit-of-requests-and-decisions.md)): every AI request that the engine answers is an append-only record, and every decision on it an event (`applied` also has its committed operation). A request refused before or by the engine leaves no record, only a log line without project content ([ai-proposals.md](ai-proposals.md) §11).

## 9. Contract test matrix

1. OpenAPI validates example requests/responses; generated TS client compiles. The OpenAPI document is generated from the Pydantic models and committed as [`schemas/openapi.v1.json`](schemas/openapi.v1.json), with a drift check (API-001). Generating and compiling the TypeScript client is part of `UI-001`.
2. Valid preview has no database side effects.
3. Confirmed commit changes project head exactly once.
4. Two concurrent commits against one base revision yield exactly one winner; loser receives 409.
5. Idempotent retry does not duplicate revisions or derivation jobs.
6. Unauthorized project access cannot read snapshots or artifacts.
7. Derived plan, mesh, and schedule all identify matching source revision.
8. Unsupported geometry returns structured error, never an unhandled exception or invented output.

## 10. Deferred contracts

Professional approval signatures, alternative branches/merges (VS-04's alternatives are change sets on a base revision, not branches: [alternatives.md](alternatives.md); branches and merging stay deferred), IFC export, multi-user live editing, and detailed connection machining are not VS-01 endpoints. Add them via separate versioned design documents. Engineering load cases begin in VS-04 in [analysis.md](analysis.md): the site and its looked-up snow load (SITE-001, §2), then gravity loads, member checks, methods, and the `structural_checks` artifact (ANL-001, §3–§8). Natural-language proposals (VS-03) are specified in [ai-proposals.md](ai-proposals.md).
