# Alternatives, their comparison, targets, and the data readiness list — design specification

Introduced by VS-04 ([vs-04.md](../implementation/acceptance-tests/vs-04.md) item 16) and specified by [ALT-001](../implementation/tasks/ALT-001.md), agreed 2026-12-14. Decisions: [D138](../product/decisions/D138-vs04-alternatives-as-change-sets.md) (change sets on a base revision), [D139](../product/decisions/D139-vs04-comparing-alternatives.md) (the comparison), [D140](../product/decisions/D140-vs04-ai-and-ready-made-alternatives.md) (keeping a proposal, ready-made alternatives, no savings claims), [D141](../product/decisions/D141-vs04-goals-as-targets.md) (targets), [D142](../product/decisions/D142-vs04-inputs-for-reference-house-and-tests.md) (test data, the data readiness list), [D169](../product/decisions/D169-vs04-three-open-alternatives.md)–[D172](../product/decisions/D172-vs04-data-readiness-route-and-fixture.md). Code: `backend/src/homedesign/project/alternatives.py`, `comparison.py`, `readiness.py`; `model/commands/proposal.py` (`apply_alternative`).

An alternative answers "what if?" for a homeowner (FR-09): "straw bale or stud infill?", "pegged joints or steel plates?". It is **not a branch** of the model: branches and merging stay deferred ([interfaces.md](interfaces.md) §10). It is a short list of edits kept beside the current design, whose figures are computed, compared, and, when one is chosen, committed as one revision.

## 1. Records (migration `0009_alternatives`)

Project data outside the snapshot, append-only like revisions, operations, and proposals ([D026](../product/decisions/D026-canonical-units-identity-persistence.md)): triggers reject `UPDATE`, `DELETE`, and `TRUNCATE`. The snapshot schema does not change.

| Table | Columns | Notes |
|---|---|---|
| `alternatives` | `log_position`, `alternative_id` (`mint("alternative", project, actor, request_key)`), `project_id`, `actor_id`, `request_key`, `request_hash`, `label` (1–80 characters, trimmed), `base_revision_id`, `origin` (`user`, `proposal`, `ready_made`, `recreated`), `proposal_id`, `ready_made`, `recreated_from`, `recreated_from_version`, `created_at` | `(project_id, actor_id, request_key)` unique; checks tie each origin to its field |
| `alternative_versions` | `alternative_id`, `version` (1, 2, …), `steps` (0–20 stored steps, step references unresolved), `change` (`created`, `appended`, `removed_last`), `request_key`, `request_hash`, `actor_id`, `created_at` | version 1 is written with the record, with no key; `(alternative_id, request_key)` unique |
| `alternative_events` | `event_id`, `alternative_id` (**unique**: one event closes an alternative), `project_id`, `kind` (`chosen`, `discarded`), `actor_id`, `version`, `revision_id`, `operation_id` (`chosen` only), `created_at` | |
| `proposal_events` | gains `kind = 'kept'` and `alternative_id` (set exactly for `kept`) | [ai-proposals.md](ai-proposals.md) §7 |
| `operations` | gains `alternative_id` | every `ApplyAlternative` attempt whose alternative was found |
| `targets` | `project_id`, `version`, `targets_id`, `targets` (JSON, §8), `set_by`, `set_at` | versions per project, as `price_books` and `carbon_books` |

**Status**, derived on read, never stored:

| Condition, in order | `status` |
|---|---|
| a `chosen` event | `chosen` (with `revision_id`) |
| a `discarded` event | `discarded` |
| `base_revision_id` is not the head | `out_of_date` |
| otherwise | `open` |

The head only moves forward, so an out-of-date alternative never becomes open again. **At most 3 alternatives are `open`** per project (D169); out-of-date, chosen, and discarded ones do not count. A fourth is `ALTERNATIVE_LIMIT` (`value` 3).

## 2. Building an alternative

All routes need the project's owner ([D050](../product/decisions/D050-vs01-authentication-authorization.md)); another actor gets 404.

- **Create** (`POST …/alternatives`, `{request_key, label?, origin}`): `origin` is `{"kind": "user"}` (no steps), `{"kind": "ready_made", "ready_made": <kind>}` (§5), or `{"kind": "proposal", "proposal_id"}` (§6). In one transaction with the project row locked: a stored record with the key is replayed (200, `replayed: true`) if its request hash matches, else `IDEMPOTENCY_CONFLICT`; then the limit; then the record and version 1, on the current head (201).
- **Preview a step** (`POST …/steps/preview`, `{version, step}`): one step of the 12 step types ([interfaces.md](interfaces.md) §2), run by `propose` on the candidate of `version`, exactly as if sent alone. The body is the preview contract ([interfaces.md](interfaces.md) §3), with `impacted_artifacts` against the candidate, and no token: nothing it previews changes the head.
- **Append** (`POST …/steps`, `{request_key, version, step}`): replay by key; the alternative must be `open` (`ALTERNATIVE_NOT_OPEN`); `version` must be the latest (409 `ALTERNATIVE_VERSION_CONFLICT`, `value` the latest); at most 20 steps (`PROPOSAL_STEP_COUNT` at `steps`); `run_steps` on the base must accept the new list (its rejection names the failing step, [D100](../product/decisions/D100-vs03-proposal-step-error-paths.md)); a step that is a no-op on the candidate is `ALTERNATIVE_STEP_NOOP` at `step`. Then version + 1, `appended`. Consequential steps need no token here: the whole alternative is confirmed when it is chosen (§4).
- **Remove the last step** (`POST …/steps/remove-last`, `{request_key, version}`, D170): the same checks; version + 1 holds the steps without the last (`removed_last`). The rest were valid as a prefix, so nothing is validated again. An alternative with no step is `PROPOSAL_STEP_COUNT` at `steps` (`value` 0).
- **Discard** (`POST …/discard`, `{}`): an `open` or `out_of_date` alternative gets a `discarded` event; a discarded one is returned unchanged; a chosen one is `ALTERNATIVE_NOT_OPEN`.
- **Recreate** (`POST …/recreate`, `{request_key, label?}`, D171): only an `out_of_date` alternative (an open one is `ALTERNATIVE_NOT_OUT_OF_DATE`; a chosen or discarded one `ALTERNATIVE_NOT_OPEN`). Its latest steps run on the head, each validated again. All accepted: a new alternative (origin `recreated`) is stored with those steps, subject to the limit. One refused: nothing is stored, and the failing step's rejection is returned. The original stays `out_of_date`.

## 3. Record IDs and step references

An alternative's candidate is its latest version's steps run by `run_steps` on its base. Step `k` runs with the command ID `mint("proposal-step", project, actor, apply_id, str(k))`, where `apply_id = mint("alternative-steps", project, <the alternative's actor>, alternative_id, null)` in every version, view, comparison, and in `ApplyAlternative`. So a record an alternative creates (an opening, a section, a regenerated member) has **one ID** in the editor, the comparison, and the revision that choosing creates.

An appended step whose reference argument (`section_id`, `assembly_definition_id`, `wall_id`, `opening_id`) equals the ID an earlier step of the alternative minted for its record is stored as `{"created_by_step": j}` ([D101](../product/decisions/D101-vs03-step-references.md)), so stored steps never hold IDs that exist only on a candidate. Recreating keeps them valid on a new base.

## 4. Choosing: `ApplyAlternative`

`ApplyAlternative {alternative_id, version}` is a command ([interfaces.md](interfaces.md) §2), consequential in `vs04-change-classes-1` ([dependencies.md](dependencies.md) §4.1), previewed and committed through the existing routes. Checks, in order: unknown or another project's alternative (`DANGLING_REFERENCE` at `args.alternative_id`); chosen or discarded (`ALTERNATIVE_NOT_OPEN`); base not the command's base (`REVISION_CONFLICT`, no details: an out-of-date alternative is never applied to a new head); `version` not the latest (`ALTERNATIVE_VERSION_CONFLICT` at `args.version`, 409); then `run_steps` (1 to 20 steps, so an empty alternative cannot be chosen). One candidate, one preview listing each step with its own class, one revision, one operation. In the commit transaction, after the revision, the alternative gets its `chosen` event; `operations.alternative_id` names it; `GET …/revisions` gives `alternative_id`. A no-op commits as a no-op with no event. One `UndoToRevision` to the base restores the design before; the alternative stays `chosen`. Warnings: `PRELIMINARY_UNVERIFIED`, plus `AI_GENERATED_UNVERIFIED` for origin `proposal`.

## 5. Ready-made alternatives

`GET …/alternatives/ready-made` lists the switches that change the head, each with its steps, computed on the server from the head (never from a request):

| Kind | Steps | Offered when |
|---|---|---|
| `other_wall_assembly` | one `SetWallAssembly` to the definition not in use | the template has two definitions |
| `engineered_connections` | `SetConnectionType` to the engineered type for each junction class not already engineered, in `JUNCTION_CLASSES` order | at least one class is traditional |
| `traditional_connections` | likewise, to the traditional type | at least one class is engineered |

Labels: "Stud infill walls", "Straw bale walls", "All engineered connections", "All traditional connections" (`UI-007` may word them otherwise). Creating a kind that is not offered is `READY_MADE_NOT_OFFERED` at `origin.ready_made`. Afterwards a ready-made alternative is ordinary.

## 6. Keeping a proposal

`origin: {"kind": "proposal", "proposal_id"}`: the proposal must be `open` ([ai-proposals.md](ai-proposals.md) §8), else `PROPOSAL_NOT_OPEN` at `origin.proposal_id`. In the creation's transaction version 1 takes the proposal's stored steps, and the proposal gets a `kept` event naming the alternative: D093's one closing event, so it reads `kept` (with `alternative_id`) and cannot also be applied. The label defaults to its request text, cut to 80 characters. Keeping calls no engine and works with the AI off.

## 7. The comparison

`GET …/comparison?alternatives=<id>,…` (default: every open alternative, oldest first; at most 3, each `open`, else `ALTERNATIVE_NOT_OPEN` at `alternatives[i]`). Column 0 is the current design, read as the artifact routes read it; each further column is an alternative at its latest version, its five artifacts (`timber_schedule`, `assembly_schedule`, `preliminary_estimate`, `structural_checks`, `embodied_carbon`) derived from its candidate with the current tables, overrides, and site, reusing a stored row with the same fingerprint ([artifacts.md](artifacts.md) §2.3), **never stored**. A comparison is never stale; it names each column's fingerprints.

**The same figures as the revision:** each of an alternative's five payloads equals, byte for byte in canonical JSON, and with the same fingerprint, the payload of the revision that `ApplyAlternative` of that version creates (D139, AC4-08). This is a tested invariant.

| Row | From | Content |
|---|---|---|
| `cost` | `preliminary_estimate` | `status` (`complete`, `partial`, `none`, or `not_available` when the artifact failed), `totals` (`low_minor`, `high_minor`, USD) only when complete, the `missing` texts |
| `carbon` | `embodied_carbon` | the fossil A1–A3 `totals`, gated the same way; `stored` beside it, never subtracted; the `missing` texts |
| `structure` | `structural_checks` | `summary`'s counts and `text`; `over_capacity_flag` when `over_capacity` > 0 |
| `heat_loss` | `assembly_schedule` | `thermal.all_walls.u_value_w_m2_k` when known, else `missing_information` with the count of missing layer values |
| `quantities` | `timber_schedule`, `assembly_schedule` | frame timber volume (the aggregates' `volume_m3` summed in order), net wall area, connections by type |
| `changes` | `ApplyAlternative`'s preview | `is_noop`, the step count, the count of field changes, and the added, removed, and updated counts of members, connections, walls, and wall framing; null for the current design |

Each column names its `source` (the revision, or `{alternative_id, version, label, origin, base_revision_id}`) and, per artifact, `generator_id`, `generator_version`, `input_fingerprint`, and `status`. Warnings: `PRELIMINARY_UNVERIFIED`, plus `TEST_VALUES` when any column's artifact carries it.

**"Lowest"** (`lowest_cost`, `lowest_carbon`; the carbon figure is the fossil total): null with fewer than two columns; `missing_information` if any figure is not complete; `lowest` naming the column whose high is below every other column's low, with that column's `over_capacity` flag beside it; otherwise `ranges_overlap`. No "balanced", no score, no difference or "saves" figure (D139).

**The detailed view:** `GET …/alternatives/{aid}/artifacts/{type}?version=` returns any artifact of the candidate, not stored, `head: false`; `…/views` returns `plan2d` and `mesh3d` (D117's Before / After); `…/snapshot` the candidate's canonical bytes for the editors' alternative mode.

## 8. Targets

`PUT …/targets` with `{format: 1, budget: {currency: "USD", amount_minor} | null, carbon_kg | null, wall_u_value_w_m2_k | null}`; validation in D035's stages: shape and types (stage 1), `amount_minor` and `carbon_kg` safe integers ≥ 1 and the U-value above 0 and at most 10 (`OUT_OF_RANGE`, stage 3), a currency other than USD (`UNSUPPORTED_VALUE`, stage 4). 201 `{targets_id, version, set_at}`; `GET` returns the latest or `{targets: null}`. Not a command: no revision, operation, or stale artifact (no artifact reads targets).

Each comparison column states, per set target:

| Target | Figure | `within` | `over` | `straddles` | `missing` |
|---|---|---|---|---|---|
| Budget | cost total | high ≤ target | low > target | low ≤ target < high | cost not complete |
| Carbon | fossil A1–A3 total | high ≤ target | low > target | low ≤ target < high | carbon not complete |
| Wall heat loss | U-value | U ≤ target | U > target | — | U not known |

Words: "Within target", "Over target", "Range straddles target", "Missing information". Never "requirement met" or "compliant".

## 9. Errors

404 for an unknown or another project's alternative. 422 `VALIDATION_FAILED` with `ALTERNATIVE_NOT_OPEN`, `ALTERNATIVE_NOT_OUT_OF_DATE`, `ALTERNATIVE_LIMIT`, `ALTERNATIVE_STEP_NOOP`, `READY_MADE_NOT_OFFERED`, `PROPOSAL_NOT_OPEN`, or the steps' own rejections (whose top-level code follows their stage, so `PROPOSAL_STEP_COUNT` is `UNSUPPORTED_CONFIGURATION`). 409 `ALTERNATIVE_VERSION_CONFLICT`, `IDEMPOTENCY_CONFLICT`, `REVISION_CONFLICT`. None of these routes returns 503. The codes are in [building-model.md](building-model.md) §6.1.

## 10. The AI

The AI sees nothing of this ([D096](../product/decisions/D096-vs03-what-the-ai-sees.md), D140): no alternative, target, comparison, table, override, or figure; `ai-context-1` is unchanged, and `homedesign.ai` imports nothing from `homedesign.project`. The prompt, `proposal-2`, tells it never to say or imply that a change makes the design cheaper, lower in carbon, stronger, or within loads ([ai-proposals.md](ai-proposals.md) §4.2). Ready-made alternatives and keeping a proposal need no AI.

## 11. The data readiness list

`GET …/data-readiness?revision_id=` (the head when omitted), D172: what the revision's figures still lack, from the artifacts:

- **`tables`:** prices, carbon, design values, and dead loads, each `{kind, table, version, test_values}`, from the payloads' table identities;
- **`site`:** `{set, snow, elevation}`, each result's `status`, `reason`, `provider`, and `test_values`; never coordinates or values ([D131](../product/decisions/D131-vs04-private-site.md));
- **`items`:** the estimate's `missing` (`{source: "cost", key, part, category, text}`), then the carbon artifact's (`{source: "carbon", key, part, text}`), then each distinct "Missing information" text of the checks' members, with how many members it affects, in order of first appearance (`{source: "checks", text, members}`); an artifact that failed adds one item with its status.

An override is a value: the list is what nobody has supplied. On D142's test data it is empty, and every table is test values. `backend/tests/fixtures/data-readiness-reference-house-001.json` pins the list for a new Reference House 001 on the **real** tables, with no books and no site; a change is a reviewed diff (regenerate with `HOMEDESIGN_UPDATE_GOLDEN=1`).
