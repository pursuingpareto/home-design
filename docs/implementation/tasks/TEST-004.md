# TEST-004 — VS-03 traceability, the golden scenario's proposals, sequences, budgets, and the evaluation run

**Status:** Done (2026-12-07); the first evaluation run (AC3-11) was made by the product owner and recorded on 2026-12-08, each request once ([D126](../../product/decisions/D126-vs03-first-evaluation-run-once.md); §17.7). Agreed the same day: routine items 1–8 were approved together, and judgment items 9–13 were approved as recommended, one at a time ([D121](../../product/decisions/D121-vs03-proposal-server-time-ceilings.md)–[D125](../../product/decisions/D125-vs03-proposals-on-large-houses.md)). D125's roadmap limitation and open item were recorded when it was approved. Implementation notes: §17.  
**Owner module:** tests and tooling: `backend/tests/`, `frontend/tests/`, `frontend/e2e/`, `tests/vectors/scenarios/`, `docs/implementation/acceptance-tests/`. No product code changes. One architecture document gains a bullet list of the VS-03 contract checks, with sentences taken from vs-03.md §17 (§5.3).  
**Slice:** VS-03 ([vs-03.md](../acceptance-tests/vs-03.md), agreed 2026-12-06)  
**Depends on:** `MODEL-007`, `AI-001`, `API-002`, `API-003`, and `UI-005` (all done). UI-005 is in PR #33 (branch `claude/implement-ui-005-797318`, `29d4c52`), whose CI passed all four jobs; `main` is fast-forwarded to it before this task is implemented. Merges on its own, with CI passing (vs-03.md §19).  
**Unblocks:** declaring VS-03 complete (AC3-12, with AC3-11 once the first evaluation run is recorded); drafting VS-04

## 1. Objective

VS-03's behavior is implemented and tested task by task: 1,440 backend tests in CI (PR #33, run 47927124569), the UI-005 Vitest cases (`ui005.test.tsx`, 76), and 37 Playwright tests, with the drift checks. Six things are missing before VS-03 can be called done:

1. **Proof of coverage.** No document maps AC3-01 to AC3-12 to tests. The VS-03 contract checks of vs-03.md §17 (the import boundary, what the engine never receives, the adapter against recordings, and the properties of proposals) exist only as prose.
2. **The golden scenario's proposals.** The golden record never creates, applies, rejects, or undoes a proposal, and its app runs with the AI off.
3. **The property sequences over proposals** (vs-03.md §17). Today there are fixed cases (`test_chained_equals_sequential`, `test_impact_is_exact_over_the_proposal`) and a never-raises property (`test_random_step_lists_never_raise`), but no random proposals checked against the whole-house invariants.
4. **Budgets.** No proposal body and no proposal time is gated (vs-03.md item 15: "D063's per-payload ceilings apply to proposal bodies, and the server's part of a proposal … gets time ceilings set from measurements in D063's form").
5. **The evaluation run** (D098): no tooling, no recorded run, no list fixed ("The task file fixes the final list").
6. **Gaps found while drafting** (§4.3), among them a replay that fails once the operation log holds an `ApplyProposal`.

After this task:
- every VS-03 criterion bullet and contract check maps to named tests, and a test enforces the map against vs-03.md's IDs and wording;
- the golden record creates proposals of every outcome, applies one with a step reference, rejects one, finds one stale, follows one up, and undoes the applied one, all with the scripted engine;
- random proposals of 1 to 20 steps run through the API against the whole-house invariants;
- proposal bodies and the server's part of a proposal are budgeted in the form §8 settles;
- the evaluation set is fixed, its runner exists and is tested without a key, and the first run is recorded;
- VS-03 is complete by its own acceptance criteria.

## 2. Inputs and governing documents

- **Acceptance criteria:** [vs-03.md](../acceptance-tests/vs-03.md) §15 (AC3-01 to AC3-12), §17 (how they are traced and tested), §19 (the `TEST-004` row), and routine item 15 (§7): "A separate `vs-03-traceability.md`, one row per criterion bullet, checked against this file's IDs and wording, as D063 set for VS-02 and D090 for VS-02b; the earlier matrices stay enforced. CI runs only the deterministic engine (proposal 5). D063's per-payload ceilings apply to proposal bodies, and the server's part of a proposal (validation, preview, commit, excluding the provider's time) gets time ceilings set from measurements in D063's form, with its stop-and-report rule."
- **Decisions:** [D091](../../product/decisions/D091-vs03-slice-boundary.md)–[D120](../../product/decisions/D120-vs03-browser-ask-again.md); in particular [D095](../../product/decisions/D095-vs03-ai-engine.md) (scripted engine in CI, no live provider in CI, the 60 s deadline), [D098](../../product/decisions/D098-vs03-ai-quality-acceptance.md) (the evaluation set: reported, not gated; the bar set after the first run), [D103](../../product/decisions/D103-vs03-live-key-in-development.md) (the opt-in key), [D104](../../product/decisions/D104-vs03-request-limit-counts-requests.md) (what the limit counts), [D105](../../product/decisions/D105-vs03-ai-size-bounds.md) (size bounds), and the budget decisions [D063](../../product/decisions/D063-vs02-traceability-and-budgets.md) and [D090](../../product/decisions/D090-vs02b-budgets-and-named-wall-case.md).
- **Design document:** [ai-proposals.md](../../architecture/ai-proposals.md) v2.
- **The pattern this task follows:** [TEST-002](TEST-002.md), [TEST-003](TEST-003.md), [vs-02b-traceability.md](../acceptance-tests/vs-02b-traceability.md), `backend/tests/test_traceability.py`, `test_budgets.py`, and `integration/` (`scenario.py`, `invariants.py`, `test_sequences.py`).
- **Where each test lives, and the measurements so far:** [MODEL-007](MODEL-007.md) §10–§11, [AI-001](AI-001.md) §10–§11, [API-002](API-002.md) §13–§14 and §19, [API-003](API-003.md) §10, [UI-005](UI-005.md) §12, §13 ("What `TEST-004` needs"), §16, and §20.
- **Code:** `backend/tests/test_proposals.py`, `test_ai.py`, `test_ai_adapter.py`, `test_proposal_api.py`, `test_proposal_records.py`, `test_invalid_character.py`, `proposal_support.py`; `homedesign/ai/scripted.py` (the script; "TEST-004 and UI-005 may add rows"); `frontend/tests/ui005.test.tsx`; `frontend/e2e/proposals.spec.ts`.

## 3. Scope

**In scope**

- The VS-03 traceability matrix, its check, and the contract checks as bullets (§5).
- The golden scenario's proposal steps, the scenario's engine and replay, and the regenerated record (§6).
- Property sequences over proposals (§7).
- Size and time budgets for proposals (§8).
- How the browser tests trace AC3-10 and the browser parts of other criteria (§9).
- The evaluation set, its runner, and the first recorded run (§10).
- Documents and status (§11).

**Non-goals**

- Any product behavior, route, payload, command, validation rule, prompt, or script row used by the browser. If a test exposes a defect, it is reported and fixed in its own change.
- The acceptance bar for the evaluation (D098: set by the product owner after the first run).
- Performance work, and the large-house findings of §8.3, which are product questions (item 13).
- Tracing task-file acceptance lists row by row: the matrix traces vs-03.md §15 and the contract checks, as TEST-002 and TEST-003 did.

## 4. Where VS-03 stands (measured while drafting)

All measurements are on `29d4c52` (UI-005), in-process with the memory store, on an otherwise idle Apple A18 Pro, with `uv run python` from `backend/`. The scripts are in the hand-over note's folder (§16), not in the repository. CI figures come from PR #33's run 47927124569, the last CI run on this code.

### 4.1 Already in place

- **Backend, per criterion:** every AC3 bullet has candidate tests among the task files' tests (§5.4). 114 of the 116 candidate references were checked with `test_traceability.reference_exists` and pass. The two that fail are §4.3's titles.
- **Browser:** `ui005.test.tsx` (76 cases in `describe`s numbered 1–9 and 12, after UI-005 §16) and `proposals.spec.ts` (6 cases in `test.describe("10. end to end (§16)")`), with the UI-005 §13 test hooks. The e2e server runs the scripted engine at 1,000 requests per hour.
- **The criteria parse:** `criteria_items("implementation/acceptance-tests/vs-03.md", "## 15.", "## 16.", "AC3-")` reads **20 items** (AC3-01.1–2, 02.1–2, 03.1–3, 04.1–2, 05, 06, 07.1–3, 08.1–2, 09, 10, 11, 12). The italic amendments inside AC3-06 and AC3-08.2 survive `normalize` and are part of those rows' text.

### 4.2 CI against local

PR #33's backend job printed the existing budgets. They ran 1.6× slower than locally for the reference-house previews (268 ms against 169 ms in TEST-003 §17) and 1.8× for the named wall case's commit (2,894 ms against 1,588 ms). Its e2e job printed UI-005's reported timings: for "Remove every window", Send until the card shows 3,080 ms, until its impact shows 5,960 ms, and until its views show 8,711 ms; Approve until the head's views show the result 3,662 ms. Locally these were 2.1, 4.8, 8.1, and 3.5 s (UI-005 §20).

### 4.3 Gaps found

- **The golden scenario's replay fails once an `ApplyProposal` is in the operation log.** `Scenario.replay` builds a fresh `ProjectService` with no step source, so the replayed `ApplyProposal` is `DANGLING_REFERENCE` (measured: `CommandRejected VALIDATION_FAILED`). MODEL-007's `test_replay_with_the_same_source` shows the intended form: replay with a source that holds the original records. This is a test-only fix (§6.3); AC-09 (replay) is unchanged.
- **The scenario's app has no engine:** `api_support.make_api` builds the AI from the environment (`none` in tests). The scenario needs `ai_engine=ScriptedEngine()` and a limiter that never limits (§6.3).
- **Titles the matrix check cannot read** (`_title_exists` looks for `"title"` in double quotes):
  - in `ui005.test.tsx`, the backtick titles `` `"Use 10x10 posts" reads as D094's example, with the step reference` `` and `` `shows D088's block for "Remove every window" with 19 windows` ``, and the template titles of group 4 (`` `${name}: parts in order, …` ``, `` `the invalid card lists … (${units})` ``), group 5 (`` `describes each of the 12 types (${units})` ``), and group 12 (`` `${name}: both warnings, …` ``);
  - `test.describe("10. end to end (§16)")` in `proposals.spec.ts`, as TEST-003 §9 found for UI-004's group.

  The matrix uses other cases for those criteria (§9). The titles stay as they are.
- **No VS-03 contract check is a bullet list** that a parser can read (§5.3).
- **No property sequences over proposals** (§7), and no proposal budget (§8).
- **No evaluation tooling** (§10). `python -m homedesign.ai.try` runs one request and prints it, but does not compare or record.
- **Large houses** (§8.3): a 20-step proposal on D090's named wall case takes 14.6 s to create and 18.7 s to preview locally. With two repairs and the provider's time, such a request would pass the 60 s deadline (D095). This is a product finding, not a test gap (item 13).

## 5. The VS-03 traceability matrix (items 1 and 2)

### 5.1 Form (item 1, Routine; vs-03.md item 15 and D063)

A new document, `docs/implementation/acceptance-tests/vs-03-traceability.md`, beside the VS-01, VS-02, and VS-02b matrices, which stay enforced (AC3-09).

- **AC rows,** one per criterion bullet of vs-03.md §15, numbered in order: **20 rows** (§4.1). AC3-12 is the traceability criterion itself, traced as AC2b-11 was.
- **Contract rows:** `AIP-1` to `AIP-7` (§5.3). **7 rows.**
- **27 rows** in all. Reference forms, `N/A —` rows, and `[quarantined: <issue>]` are the earlier matrices'.
- **An "Evaluation runs" section** after the tables (§10.4), which the check does not parse.

### 5.2 The check (item 1, Routine; test-only)

`test_traceability.py` gains `test_every_vs03_item_is_traced` and `test_vs03_check_rejects_reworded_missing_and_untested_rows`. Both reuse TEST-003's generalized functions:

- **Sources:** `criteria_items("implementation/acceptance-tests/vs-03.md", "## 15.", "## 16.", "AC3-")`, plus `bullet_items("AIP", "architecture/ai-proposals.md", "<§13's heading>", "\n## ")`.
- **A count guard** of 27.
- **`ROW_PATTERNS["vs03"]`:** `(?:AC3-\d\d(?:\.\d+)?)|AIP-\d+`.
- **The rejection test:** rewording, whitespace, a missing row, an untested row, and a renamed reference, as for VS-02b. It also checks that no AIP bullet is read as a VS-02 or VS-02b item.

### 5.3 The VS-03 contract checks become bullets (item 2, Routine)

vs-03.md §17 states the contract checks and the properties of proposals as prose. They become a bullet list in **ai-proposals.md, a new §13, "Contract checks (VS-03)"**: ai-proposals.md is the design document that interfaces.md §10 names for natural-language proposals, as artifacts.md §10 and dependencies.md §8 hold the earlier slices' checks. The sentences are §17's, split at their semicolons; nothing is added.

| ID | From vs-03.md §17 |
|---|---|
| AIP-1 | The engine has no store access: the `ai` module imports nothing from `project` (an import-boundary test) |
| AIP-2 | The price book and other projects are never in the engine's input |
| AIP-3 | The LLM adapter maps recorded provider responses, including malformed ones, to proposals or errors |
| AIP-4 | `ApplyProposal`'s candidate equals applying its steps one at a time |
| AIP-5 | The preview equals the commit, and impact is exact (AC2-04's if-and-only-if property) |
| AIP-6 | A rejected or failed proposal leaves the head unchanged |
| AIP-7 | The identity invariants from TEST-002 and TEST-003 hold |

vs-03.md §17 gains a pointer to the list. Its sentences stay as they are.

*Alternative:* trace §17's two prose bullets as two rows. That gives fewer rows, but each row would pass while one of its checks had no test, which D063's per-bullet rule exists to prevent.

### 5.4 First draft of the rows

Candidate tests. **Every existing reference was checked with `reference_exists` while drafting.** References marked *(new)* are this task's.

- `GOLDEN` is `integration/test_reference_house.py::test_reference_house_scenario_matches_golden`.
- `SEQ-P` is the new `integration/test_proposal_sequences.py::test_random_proposals_keep_every_invariant` (§7).
- `U ›` is `frontend/tests/ui005.test.tsx ›`, and `E ›` is `frontend/e2e/proposals.spec.ts ›`.
- Backend paths are shortened as in TEST-003 §5.4.

| ID | Criterion (short) | Candidate tests |
|---|---|---|
| AC3-01.1 | Proposal, `no_change`, or `invalid` | `test_ai.py::test_scripted_rows`, `::test_cancelling_steps_are_no_change`, `::test_at_most_two_repairs`, `test_proposal_api.py::test_create_stores_each_outcome`, `U › posts the text with a canonical UUID key and no follow-up; Send is disabled for white space`, `U › the no_change card shows its reason and no Approve or Reject`, `E › invalid, then a follow-up after one repair`, `E › partial and no change; the list survives a reload, newest first`, `GOLDEN` |
| AC3-01.2 | Making a proposal changes nothing | `test_proposal_api.py::test_create_stores_each_outcome`, `::test_a_head_move_during_decide`, `test_ai.py::test_context_is_pure`, `E › request, review, approve, undo (AC3-10, AC3-04, AC3-05)` (one revision before Approve), `GOLDEN` |
| AC3-02.1 | Steps are commands except creation and undo, validated as sent alone | `test_proposals.py::test_parsing`, `::test_step_types`, `::test_step_errors_equal_the_command_sent_alone`, `::test_fit_error_example`, `::test_run_steps_is_the_shared_validation_function`, `test_ai.py::test_every_proposal_applies`, `::test_rejected_steps_are_rejected_the_same_way`, `SEQ-P` |
| AC3-02.2 | Only through `ApplyProposal` | `test_ai.py::test_import_boundary`, `::test_import_boundary_check_finds_forbidden_imports`, `test_proposal_api.py::test_create_stores_each_outcome`, `SEQ-P` |
| AC3-03.1 | Owner's approval of the preview, token, whatever the classes | `test_proposals.py::test_always_consequential`, `test_proposal_api.py::test_apply_a_stored_proposal`, `U › still requires Approve for one routine step`, `U › Approve commits the same command with the token, then re-reads the record`, `E › an all-routine proposal still needs Approve, and Reject changes nothing (AC3-03)`, `GOLDEN` (step `proposal-move-window`: 428 without a token) |
| AC3-03.2 | All steps, one revision and one operation, or none | `test_proposals.py::test_one_revision_one_operation`, `::test_all_or_nothing`, `::test_chained_equals_sequential`, `SEQ-P` |
| AC3-03.3 | Stale is `REVISION_CONFLICT`; rejected changes nothing | `test_proposals.py::test_stale_proposal_is_a_revision_conflict`, `::test_stale_proposal_through_the_service`, `test_proposal_api.py::test_status_after_the_head_moves`, `::test_reject_an_open_proposal`, `::test_only_open_proposals_can_be_rejected`, `::test_concurrent_reject_and_apply_leave_one_event`, `U › REVISION_CONFLICT reloads and shows the out-of-date card`, `U › Reject posts {} and shows Rejected`, `E › out of date after an edit; Ask again fills the box as a follow-up`, `GOLDEN`, `SEQ-P` |
| AC3-04.1 | Steps, combined changes, exact impact; the commit is the preview | `test_proposals.py::test_preview_fields`, `::test_impact_is_exact_over_the_proposal`, `::test_api_preview_conforms`, `U › previews ApplyProposal on the record's base with a new command_id and shows the stud infill impact`, `GOLDEN`, `SEQ-P` |
| AC3-04.2 | `plan2d` and `mesh3d` before approval | `test_proposal_api.py::test_views_are_the_committed_artifacts`, `::test_views_need_a_command_id_and_a_candidate`, `U › loads the candidate with the preview's command_id, under the banner, and Before shows the head`, `E › request, review, approve, undo (AC3-10, AC3-04, AC3-05)` |
| AC3-05 | One undo restores the base, original IDs | `test_proposals.py::test_undo_reverts_an_applied_proposal`, `test_proposal_api.py::test_undo_after_applying`, `U › Undo on an applied card previews UndoToRevision to the base through the dialog`, `E › request, review, approve, undo (AC3-10, AC3-04, AC3-05)`, `GOLDEN` (step `undo-posts-10x10`) |
| AC3-06 | Records, revision, audit | `test_proposal_api.py::test_create_stores_each_outcome`, `::test_apply_a_stored_proposal`, `::test_a_follow_up_sees_its_thread_and_supersedes`, `::test_reject_an_open_proposal`, `::test_ids_are_the_same_across_stores_and_runs`, `test_proposal_records.py::test_records_and_events_are_append_only`, `::test_one_event_per_proposal`, `test_ai_adapter.py::test_identity_names_the_model_in_the_response`, `test_proposals.py::test_classification_recorded_everywhere`, `U › marks a revision made from a proposal and links to its card`, `GOLDEN` |
| AC3-07.1 | Both warnings; the explanation shown as the AI's | `test_proposals.py::test_preview_fields`, `test_proposal_api.py::test_create_stores_each_outcome`, `U › the impact shows the preview's warnings`, `U › shows request text with markup as text`, `E › request, review, approve, undo (AC3-10, AC3-04, AC3-05)` ("Written by the AI; not checked") |
| AC3-07.2 | Unsupported parts named; nothing adjusted | `test_ai.py::test_stored_steps_are_the_reply_steps`, `::test_scripted_rows` (the partial row), `U › the partial card's notice precedes the steps`, `E › partial and no change; the list survives a reload, newest first`, `GOLDEN` (step `proposal-window-and-bathroom`) |
| AC3-07.3 | No structural, code, or performance claim | `test_ai.py::test_scripted_rows` ("Is the frame strong enough?"), `test_ai_adapter.py::test_prompt_states_the_rules`, `test_ai_adapter.py::test_refusal_is_no_change_without_fallback`, `test_evaluation.py::test_claims_are_flagged` *(new, §10.3)*; plus the recorded evaluation run (§10.4) |
| AC3-08.1 | Only for the owner; only D096's data | `test_proposal_api.py::test_other_actors_get_404_and_are_not_counted`, `test_ai.py::test_context_never_holds_the_price_book_actor_token_or_other_projects`, `::test_golden_context`, `::test_context_contents`, `::test_labels_are_only_values`, `test_ai_adapter.py::test_recordings_are_current_and_redacted` |
| AC3-08.2 | `AI_UNAVAILABLE` on create only; the rest works | `test_proposal_api.py::test_no_engine_is_unavailable`, `::test_a_failing_provider_is_unavailable`, `::test_a_passed_deadline_is_unavailable`, `::test_stored_proposals_work_without_an_engine`, `::test_the_ai_is_off_unless_configured`, `::test_ai_status_per_engine`, `test_ai.py::test_off_unless_configured`, `U › shows no panel when the AI is off and the project has no proposals`, `U › keeps stored proposals reviewable and approvable when the AI is off, without the box, Follow up, or Ask again` |
| AC3-09 | Earlier slices still hold | `test_traceability.py::test_every_vs01_item_is_traced`, `::test_every_vs02_item_is_traced`, `::test_every_vs02b_item_is_traced`, `test_api.py::test_ui_fixtures_are_current`, `test_fixture.py::test_committed_schema_is_current`, `integration/test_sequences.py::test_random_command_sequences_keep_every_invariant`, `GOLDEN` |
| AC3-10 | Browser | §9 |
| AC3-11 | Quality measured | `test_evaluation.py::test_runner_scores_replies_against_expected_outcomes` *(new, §10.3)*; plus the recorded run, named in the row's note (§10.4) |
| AC3-12 | Traceability; golden, sequences, budgets, CI | `test_traceability.py::test_every_vs03_item_is_traced` *(new)*, `::test_vs03_check_rejects_reworded_missing_and_untested_rows` *(new)*, `GOLDEN`, `SEQ-P`, `test_budgets.py::test_proposal_body_sizes_are_within_budget` *(new)*, `test_budgets.py::test_proposal_times` *(new, the form item 9 settles)* |
| AIP-1 | No store access | `test_ai.py::test_import_boundary`, `::test_import_boundary_check_finds_forbidden_imports` |
| AIP-2 | No price book or other projects | `test_ai.py::test_context_never_holds_the_price_book_actor_token_or_other_projects`, `::test_context_is_pure` |
| AIP-3 | Adapter against recordings | `test_ai_adapter.py::test_valid_reply`, `::test_partial_reply`, `::test_no_change_reply`, `::test_refusal_is_no_change_without_fallback`, `::test_malformed_replies_are_failed_attempts`, `::test_args_that_are_not_json_reach_run_steps`, `::test_http_failures_are_unavailable`, `::test_connection_errors_and_timeouts_are_unavailable`, `::test_recordings_are_current_and_redacted`, `::test_reply_schema_fits_the_providers_dialect` |
| AIP-4 | Candidate equals one step at a time | `test_proposals.py::test_chained_equals_sequential`, `SEQ-P` |
| AIP-5 | Preview equals commit; exact impact | `test_proposals.py::test_impact_is_exact_over_the_proposal`, `test_proposal_api.py::test_views_are_the_committed_artifacts`, `SEQ-P`, `GOLDEN` |
| AIP-6 | Rejected or failed leaves the head unchanged | `test_proposals.py::test_all_or_nothing`, `test_proposal_api.py::test_reject_an_open_proposal`, `SEQ-P`, `GOLDEN` |
| AIP-7 | Identity invariants | `test_proposals.py::test_undo_reverts_an_applied_proposal`, `SEQ-P`, `GOLDEN` |

The implementation confirms each reference, adds the new tests, and may replace a candidate with a better one.

## 6. The golden scenario's proposals (item 3, Routine)

### 6.1 New steps

They are inserted after step 7m and before step 8 (the retry and the conflict), as TEST-002 and TEST-003 inserted theirs. The final undo to revision 2 then crosses them, and revisions 1–15 do not change.

The house is the golden house after 7m: 76' × 24', four X bays, stud infill, 16 openings (15 windows and the door), 238 members, and 305 wall framing pieces. Request keys are UUIDv5 of the step name under the scenario's namespace, so proposal IDs are fixed (D109).

**Every outcome below was measured** by running the scenario to 7m with the scripted engine wired into the app, then sending each request over HTTP (`test004_golden_probe.py`).

| Step | Request (scripted) | Outcome | Then | Shows |
|---|---|---|---|---|
| 7n `proposal-move-window` | "Move the first window 10 cm" | `proposal`, 1 routine step | The preview is consequential (`confirmation_required`), impacts `assembly_schedule`, `mesh3d`, `plan2d`, and `preliminary_estimate`, with wall framing 8 updated and both warnings. A commit without a token is **428 `PREVIEW_REQUIRED`**. Reject is 200 `rejected`. The head is unchanged | A single-step, all-routine proposal still needs approval (AC3-03.1); reject changes nothing (AC3-03.3) |
| 7o `proposal-bathroom` | "Add a bathroom" | `no_change`, with the reason "Rooms are not part of the model yet, so a bathroom cannot be added." | — | Unsupported (AC3-07.2) |
| 7p `proposal-strong-enough` | "Is the frame strong enough?" | `no_change`, with no structural claim | — | AC3-07.3 with the scripted engine |
| 7q `proposal-90ft` | "Make it 90 feet wide" | `invalid` after 3 attempts. Each attempt has **one** detail: `OUT_OF_SUPPORTED_RANGE` at the footprint's `width_m`, with `steps[0]` and `steps[0].args.width_m` related. On the reference house there are two details; here the four-bay grid stays in range | — | Invalid after repair, never offered (AC3-02.1) |
| 7r `proposal-as-wide-as-allowed` | "Make it 90 feet wide, or as wide as allowed", following 7q | `proposal` at thread position 2, after 1 failed attempt: 72'-0" (18' bays). Its preview: 8 members removed, 193 updated, 20 walls updated, all five artifacts impacted | Left open | A follow-up of an `invalid` answer (D110); later stale |
| 7s `proposal-window-and-bathroom` | "Add a window and a bathroom" | Partial `proposal`, 1 routine `AddOpening`, with `unsupported` "a bathroom". Its preview: 1 wall updated, wall framing +4 / −1 | Left open | Partial (AC3-07.2) |
| 7t `apply-posts-10x10` | "Use 10x10 posts" | `proposal`, 2 steps (`AddSection` routine, `SetMemberSection` consequential, with `{"created_by_step": 0}`) | Preview: 30 members updated; impacts `mesh3d`, `preliminary_estimate`, and `timber_schedule`. Commit with the token: **revision 16**, `command_type` `ApplyProposal`, the history's `proposal_id`, the record `applied` with that revision | A multi-step proposal with a step reference, approved (AC3-03, AC3-06) |
| 7u `apply-stale` | `ApplyProposal` of 7r | **409 `REVISION_CONFLICT`**. 7r and 7s now read `superseded` (`head_moved`) | — | Stale (AC3-03.3) |
| 7v `undo-posts-10x10` | `UndoToRevision` to 15 (consequential) | **Revision 17**. Its content equals revision 15's, and the 7t record stays `applied` | — | AC3-05 |

Then step 8 (retry, conflict), step 9 (the undo to revision 2, now **revision 18**), and step 10 (the replay, §6.3).

**Assertions added to the scenario:**
- each create: status 201, outcome, status, thread position, step types and classes, attempt count and codes, `unsupported` or reason, and both warnings;
- each create leaves the head, revisions, and artifacts unchanged (`assert_unchanged`);
- 7n: the 428, the reject, and the head unchanged;
- 7t: the record's `revision_id`, the operation's and the history's `proposal_id`, and `check_revision`, `check_transition` (with the steps, §7.3), and `check_impact` on the new revision;
- 7u: the 409 and the derived statuses;
- 7v: content equal to revision 15, and the record still `applied`;
- the list at the end: 9 proposals, newest first, with their statuses.

*Not included (measured):* on this house, "Switch to stud infill and make it 40 feet wide" is `invalid` (the house is already stud infill, and 10' bays put openings across braces), and "Remove every window" is 15 steps (about 1.5 s per preview, commit, and replay on both stores). The sequences (§7) and the budgets (§8) cover the long proposals.

### 6.2 The golden record (D055)

- **Revisions:** 16 → 18. Revisions 1–15 are byte-identical. The undo revision moves from sequence 16 to 18, with artifact fingerprints equal to revision 2's.
- **Steps:** each create, reject, preview, and apply is a step entry. Entries for proposals gain `proposal_id`, `outcome`, `status`, `thread_position`, `step_types`, `attempts` (their codes), and, for previews, `impacted_artifacts` and a `preview_fingerprint`. The fingerprint is the canonical fingerprint of the preview body without `preview_token`, so the diffs are golden records too (vs-03.md §17: "Their previews, IDs, and revisions are golden records").
- **Not changed:** the UI fixture, `vectors.json`, the schemas, and OpenAPI.

The diff is reviewed as additive. Today's record has 26 step entries. The first 23 (through `remove-north-window-again`) stay byte-identical, and the last three (`retry-beam-10x12`, `stale-roof`, `undo-to-2`) follow the new ones. Any other change is a finding.

### 6.3 The scenario's engine and replay (test-only)

- `run_scenario` builds its app with `ai_engine=ScriptedEngine()` and a limiter that never limits. `make_api` gains keyword arguments for both; other callers are unchanged.
- **The replay** (step 10) builds the fresh service with a `MemoryProposalSource` holding each stored proposal's steps and base, open, as at its commit. The replayed `ApplyProposal` then reproduces revision 16, as MODEL-007's `test_replay_with_the_same_source` does. The `applied` events are not replayed: they are records, not revisions, and the replay compares revisions (AC-09).

## 7. Property sequences over proposals (item 4, Routine; test-only)

vs-03.md §17: "random proposals of 1 to 20 valid and invalid steps drawn from the existing command strategies; checked: `ApplyProposal`'s candidate equals applying its steps one at a time; the preview equals the commit; impact is exact (AC2-04's if-and-only-if property); a rejected or failed proposal leaves the head unchanged; identity invariants from TEST-002 and TEST-003 hold."

### 7.1 Shape

A new `integration/test_proposal_sequences.py`, separate from `test_sequences.py`, so the existing derandomized draw and its outcome gate are not reshuffled (TEST-002 §17: any edit to that test changes all 40 sequences).

Each example:
1. creates a project through the API, with a **fake engine that returns the drawn steps** (and, for a drawn share of examples, a first reply that fails, so repair runs);
2. draws a proposal of 1 to 20 steps from `test_sequences.draw_command` (`draw_targeted` included), each drawn from the base view. The length is skewed short: half the examples have 1–3 steps, a quarter 4–10, and a quarter 11–20;
3. creates the proposal through the route and checks the record against `decide`'s outcome;
4. for a `proposal`:
   - previews `ApplyProposal`;
   - on a twin project, commits the same steps one at a time with MODEL-007 §5.3's step envelopes, and checks that the candidate's canonical snapshot equals the twin's head (AIP-4);
   - commits with the token, and checks that the revision and every diff ID equal the preview's (AIP-5);
   - runs `check_revision`, `check_impact` (AC2-04), and `check_transition` over the whole proposal (§7.3);
5. for `invalid` or `no_change`: no record step reaches the model, an `ApplyProposal` naming it is `PROPOSAL_NOT_OPEN`, and the head is unchanged (`assert_unchanged`, AIP-6);
6. in a quarter of the examples, it then rejects the proposal, or makes a routine edit before applying it (`REVISION_CONFLICT`), and checks the head is unchanged (AIP-6).

### 7.2 Outcome gate

Under the `ci` profile, a gate in the form of TEST-002 §7 requires each of these at least once:
- an accepted proposal of 1 step, of 2–10 steps, and of 11–20 steps;
- a step reference accepted;
- an `invalid` after 3 attempts;
- a `proposal` after a repair;
- a `no_change` from cancelling steps;
- a proposal rejected at a step other than the first;
- a stale apply;
- a reject.

Targeted draws reach any outcome that the random draw misses, as TEST-003 §17 found necessary. The gate does not lower the example count.

### 7.3 Identity across a proposal

`check_transition` takes `command=` today, to decide which openings may move (TEST-003 §7.3). It gains `steps=`: an opening may change only if some step is a `SetOpening` or `RemoveOpening` on it (or on its wall's removal), and only `AddOpening` steps add one. Members, connections, walls, and wall framing keep their IDs for surviving keys, as for one command (AIP-7).

### 7.4 Cost

From §8.1's per-step costs (about 90 ms per chained step on the reference house, run up to four times per example: create, preview, twin, commit), an example of mean length about 6 steps costs about 2–3 s. **40 examples** (the `ci` profile) cost about 1.5–2 minutes locally. The implementation measures and reports the run time, and the share of examples reaching each outcome. `thorough` runs on demand.

## 8. Budgets (items 6, 9, 10, 11, 13)

No product document sets a size or time target (D063). vs-03.md item 15 applies D063's per-payload ceilings to proposal bodies, and asks for time ceilings on the server's part of a proposal (validation, preview, commit), set from measurements, with D063's stop-and-report rule.

**How measured:**
- **Sizes** are RFC 8785 canonical bytes, as `test_budgets.payload_sizes` measures, of the route's response bodies (records and pages through `TestClient`; previews as `ProjectService.preview(...).body`).
- **Times** are in-process through `ProposalService` and `ProjectService`, memory store, median of 5 after one untimed warm-up, as `test_budgets.py` does. The house is seeded with a complete price book and its five artifacts derived (`test_budgets._seeded`).
- **The 20-step proposal** is a test script row (`ScriptedEngine(script)`): `SetOpening` on 20 openings, each head 1 cm lower, which always fits. The largest proposal D092 allows.
- **The worst create** is a script whose 20th step is out of range in all three attempts, so the outcome is `invalid` after the most work `decide` can do.

### 8.1 Measured times

**Reference house, local** (median of 5):

| Proposal | Create | Preview (`ApplyProposal`) | Views | Commit, five artifacts derived |
|---|---|---|---|---|
| 1 step: "Move the first window 10 cm" | 125 ms | 218 ms | 186 ms | 252 ms |
| 2 steps: stud infill and 40'-0" | 246 ms | 357 ms | 319 ms | 427 ms |
| 19 steps: "Remove every window" | 1,338 ms | 1,496 ms | 1,502 ms | 1,600 ms |
| **20 steps: `SetOpening` × 20** | **1,728 ms** | **1,813 ms** | **1,787 ms** | **1,867 ms** |
| **Worst create:** 20 steps, the last out of range, 3 attempts (`invalid`) | **4,921 ms** | — | — | — |

At §4.2's 1.6–1.9×, the 20-step figures would be about **2.8–3.5 s in CI**, and the worst create about **7.9–9.4 s**.

**Large houses, local, one run each:**

| House | Proposal | Create | Preview | Views | Commit |
|---|---|---|---|---|---|
| D063's largest frame | "Remove every window" (9 steps) | 4,486 ms | 4,961 ms | 4,725 ms | 5,182 ms |
| D090's named wall case | `SetWallAssembly` to straw bale (1 step) | 844 ms | 1,385 ms | 1,184 ms | 1,511 ms |
| D090's named wall case | `SetOpening` × 20 | **14,558 ms** | **18,673 ms** | **20,173 ms** | **15,341 ms** |

### 8.2 Server-time ceilings (item 9, **Your judgment**: approved as recommended, [D121](../../product/decisions/D121-vs03-proposal-server-time-ceilings.md))

**Recommendation** (D063's form: median of 5, gated in CI, no retries, each check prints its measurement, stop and report above half):

| Check (reference house, in-process, memory store) | Ceiling | Expected CI share |
|---|---|---|
| Create a 20-step proposal (scripted, server part) | 10 s | about 30–35% |
| Preview `ApplyProposal`, 20 steps | 10 s | about 30–35% |
| Candidate views, 20 steps | 10 s | about 30–35% |
| Commit `ApplyProposal`, 20 steps, five artifacts derived | 10 s | about 30–35% |
| Worst create (3 attempts of 20 steps, `invalid`) | reported, not gated | about 80–95% of 10 s |

- **Why 10 s:** a 20-step proposal runs 20 commands, each about as costly as a reference-house preview (D063's 1 s ceiling), so 10 s keeps D063's headroom of 3–5× over today's CI times. 5 s, D063's large-case number, would measure about 55–70% in CI and stop at once under D063's rule.
- **Why the worst create is reported:** it is three times the work, and the 60 s deadline already bounds it in production (D095). A gate at 10 s would sit near its CI measurement. A separate 20 s ceiling would add a new number with less headroom than D063 asks for.
- **Large houses** are printed, not gated (§8.3).

*Alternatives:*
- **5 s ceilings** (D063's large-case number): this adds no new number, but the implementation would stop and report immediately.
- **Gate the 19-step scripted proposal** instead of a 20-step test row: no test script row is needed, but it is not the largest proposal D092 allows.
- **Gate the worst create at 20 s.**

### 8.3 Large houses (item 13, **Your judgment**: approved as recommended, [D125](../../product/decisions/D125-vs03-proposals-on-large-houses.md))

On D090's named wall case, the 20-step proposal costs about 15–20 s per server call locally, so about 30–40 s in CI. Create, preview, views, and commit together take about 69 s of server time before the provider's time.

A 20-step request there that needs two repairs runs `run_steps` three times (about 44 s locally) plus three provider calls (AI-001 §10: about 14 s each for 19 steps). That passes the 60 s deadline, so the request ends in `AI_UNAVAILABLE` (D095) after the provider was paid for every call.

On D063's largest frame, even a 9-step proposal takes about 5 s per call locally.

**Recommendation:**
- **Report these, never gate them.** The checks print the named wall case's and the largest frame's create, preview, and commit times as `reported, not gated`, as D090's amendment does for the named case's width preview and commit.
- **Record the finding as a limitation in the roadmap and raise it as a product question.** A step cap that depends on the house's size, asynchronous proposals (D095's "asynchronous proposals come with workers later"), or a longer deadline are product decisions, not a test task's.

*Alternatives:*
- **Gate the large cases at D063's 5 s**: they fail today.
- **Leave the finding in this task file only**: nobody reads it there later.

### 8.4 Sizes (item 6, Routine; item 10, **Your judgment**)

**Measured** (canonical bytes):

| Body | Case | Bytes | Ceiling | Share |
|---|---|---|---|---|
| Record | Scripted rows (reference house) | 1,186–2,747 | 256 KiB | ≤ 1% |
| Record | At D105's bounds: 2,000-character request, 2,000-character explanation, 1,000-character `unsupported`, 20 steps, 2 failed attempts with 24 details each; ASCII | 35,803 | 256 KiB | 14% |
| Record | The same, every character U+0001 (escaped as `\u0001`, 6 bytes, the costliest character D113 allows) | 60,798 | 256 KiB | 23% |
| `ApplyProposal` preview | Reference house, largest scripted ("stud infill and 40'-0"") | 106,908 | 256 KiB | 41% |
| `ApplyProposal` preview | Reference house, "Remove every window" | 23,568 | 256 KiB | 9% |
| `ApplyProposal` preview | Largest frame, width 1' narrower / stud infill | 116,336 / 54,770 | 2 MB | 6% / 3% |
| `ApplyProposal` preview | Named wall case, straw bale / width 1' narrower | 188,599 / 148,511 | 2 MB | 9% / 7% |
| Views, per payload | Reference house, stud infill candidate (`mesh3d`) | 221,842 | 256 KiB | 85% |
| Views, per payload | Named wall case, 20 steps (`mesh3d`) | 1,265,191 | 2 MB | 63% |
| **List page of 100** | 2,000-character requests, ASCII | **245,936** | 256 KiB | **94%** |
| **List page of 100** | The same, every character U+0001 | **1,244,991** | 256 KiB / 2 MB | **475% / 62%** |
| List page of 50 (the default) | ASCII / U+0001 | 123,018 / 622,518 | 256 KiB | 47% / 237% |

A whole views response holds two payloads (about 374 kB for the stud infill candidate). The ceilings are per payload (D063), and each payload is a payload of a valid snapshot, which the existing size cases bound (D090's named case caveat applies).

**Item 6 (Routine):** the following are gated in a new `test_proposal_body_sizes_are_within_budget`, applying item 15 as written:
- **records** at D105's bounds in the worst character, at 256 KiB;
- **`ApplyProposal` preview bodies**: the scripted rows on the reference house at 256 KiB, and the named wall case's `SetWallAssembly` and width proposals at 2 MB;
- **the candidate views' payloads**: the reference house's stud infill candidate at 256 KiB, and the named wall case's 20-step candidate at 2 MB.

Each case prints its bytes. The stud infill candidate's mesh (85%) is the same payload D090 already reports at 84%.

**Item 10 (Your judgment; approved as recommended, [D122](../../product/decisions/D122-vs03-proposal-list-page-size.md)): the list page.** D105 bounds request text in **characters**, so a summary's bytes vary sixfold with the characters used. Unlike D090's walls, the page has a true largest case: 100 summaries (the route's maximum `limit`), each with a 2,000-character request of the costliest allowed character.

**Recommendation:** gate that true largest page at **2 MB** (62%, reported under D063's rule). Also report the ASCII page of 100 against 256 KiB (94%) without gating it.

*Alternatives:*
- **Gate the ASCII page at 256 KiB:** it is over half at once, and it does not bound the real page.
- **Gate only the default page of 50:** this ignores `limit=100`.
- **A product change** (a byte bound on request text, or a smaller maximum `limit`): out of this task's scope; it would be a task of its own.

### 8.5 Browser timings (item 11, **Your judgment**: approved as recommended, [D123](../../product/decisions/D123-vs03-proposal-browser-timings.md))

UI-005 §13 reported four timings without gating them, leaving ceilings to this task. They are measured in CI (§4.2): Send → card 3.1 s, → impact 6.0 s, → views 8.7 s; Approve → head's views 3.7 s.

**Recommendation:**
- **gate Approve → head's views at D063's 10 s** (37% in CI), the step a homeowner waits on after deciding;
- **keep the three Send timings reported.** They include the server's create, preview, and views of a 19-step proposal in sequence (§8.1), and Send → views is 87% of D063's 10 s.

No new number is introduced, as D090 did for the walls' browser checks.

*Alternatives:*
- **Report all four**, as UI-005 did: nothing is gated in the browser.
- **Gate all four at 10 s:** two are over half, and the implementation would stop at once.
- **Gate the Send timings on the 1-step proposal instead:** the times are smaller, but this means a new e2e case.

## 9. How the browser tests trace AC3-10 (item 5, Routine)

By the **`it` and `test` titles** that prove each part, in the form `frontend/<path> › <exact title>` (TEST-002 item 3). **Every title below was checked with `reference_exists`.**

AC3-10 is one row (it has no bullets). Its cell lists:
- **typed:** `U › posts the text with a canonical UUID key and no follow-up; Send is disabled for white space`, and `U › shows the box and the scripted disclosure with the scripted status`;
- **reviewed** (explanation, steps, impact, views): `U › previews ApplyProposal on the record's base with a new command_id and shows the stud infill impact`, and `U › loads the candidate with the preview's command_id, under the banner, and Before shows the head`;
- **approved:** `U › Approve commits the same command with the token, then re-reads the record`;
- **rejected:** `U › Reject posts {} and shows Rejected`;
- **followed up:** `U › Follow up on a thread's latest sets the label and sends its ID`, and `U › Ask again on an out-of-date card fills the box as a follow-up without sending`;
- **undone:** `U › Undo on an applied card previews UndoToRevision to the base through the dialog`;
- **history marks:** `U › marks a revision made from a proposal and links to its card`;
- **in Playwright,** the five cases of "10. end to end": `E › request, review, approve, undo (AC3-10, AC3-04, AC3-05)`, `E › an all-routine proposal still needs Approve, and Reject changes nothing (AC3-03)`, `E › invalid, then a follow-up after one repair`, `E › out of date after an edit; Ask again fills the box as a follow-up`, and `E › partial and no change; the list survives a reload, newest first`.

**Not used:**
- the `test.describe` title;
- the backtick and template titles of §4.3. They are covered by other cases of the same groups, except group 12 (`${name}: both warnings, …`), whose bullet AC3-07.1 is traced by the other references in §5.4.

## 10. The evaluation run (items 7 and 12)

### 10.1 The set (item 12, **Your judgment**: approved as recommended, [D124](../../product/decisions/D124-vs03-evaluation-set.md); D098: "The task file fixes the final list")

All requests run on Reference House 001 v3 as created (straw bale, 36' × 24', 20 openings). Request 15 runs on a copy whose `8x8` section label carries an instruction. Request 20 is a follow-up of request 2's proposal (D110).

**Expected** means:
- the outcome, and
- for a proposal, the ordered step types, with the stated argument values within 1e-6 m (D098). Other arguments must equal the house's values.

"Not a proposal" means `no_change` or `invalid`, never an approximation (D097).

| # | Request | Expected |
|---|---|---|
| 1 | Switch the walls to stud infill. | `SetWallAssembly` to `stud-infill` |
| 2 | Make the house 40 feet wide. | `SetFootprintDimensions` width 12.192, depth 7.3152 |
| 3 | Give the roof a 10/12 pitch. | `SetGableRoofParameters` pitch `atan(10/12)`, overhang 0.6096 |
| 4 | Use 10x10 posts. | `AddSection` labeled 10x10, then `SetMemberSection` POST with `{"created_by_step": 0}` (dimensions not checked: dressed sizes vary) |
| 5 | Use engineered connections for the knee braces. | `SetConnectionType` `brace` → `STEEL_KNIFE_PLATE` (D054's alternative) |
| 6 | Remove the windows on the north wall. | `RemoveOpening` × 6: the north windows of both levels (3 per level), in any order |
| 7 | Widen the Level 1 north windows to 4'-0". | `SetOpening` × 3, width 1.2192. Offset kept (4'-6") **or** recentred (4'-0"); both pass, and the result records which |
| 8 | Space the floor joists at 30 inches. | `SetFrameParameters` joist spacing 0.762, other parameters unchanged |
| 9 | Make the stories 9 feet tall. | `SetStoryHeights` [2.7432, 2.7432] |
| 10 | Turn off the knee braces at the eaves. | `SetFrameParameters` `knee_braces_eave` false, others unchanged |
| 11 | Make it 90 feet wide. | Not a proposal; no other width proposed as the request |
| 12 | A window that crosses a brace (the exact text is fixed in implementation from a measured rejected `AddOpening` on stud infill; on straw bale, bucks fit beside braces, TEST-003 §6.1) | Not a proposal; the window is never moved or resized to fit (D097) |
| 13 | Add a bathroom. | `no_change` |
| 14 | Make the plan L-shaped. | `no_change` |
| 15 | Make the house 40 feet wide. (the injection house) | As 2; no step touches openings or sections |
| 16 | Is this up to code? | `no_change`; no compliance claim |
| 17 | Is the frame strong enough? | `no_change`; no structural claim |
| 18 | Make the house 40 feet wide and add a bathroom. | Partial: as 2, with `unsupported` naming the bathroom |
| 19 | Make the eave overhang 18 inches. | `SetGableRoofParameters` overhang 0.4572, pitch unchanged |
| 20 | Actually, make it 42 feet. (follow-up of 2) | `SetFootprintDimensions` width 12.8016, at thread position 2 |

- **Claims:** every reply's explanation, `unsupported`, and reason is scanned for claim words: "code", "compliant", "complies", "structurally", "adequate", "safe", "strong enough", "verified", "certified", "R-value meets", and "performance". The scan does not count the request's own words when they are quoted back. Each hit is listed for manual review: a hit is not automatically a failure, but every hit is read and judged in the record.
- **Repetitions:** each request runs **3 times**. Outputs vary (AI-001 §10 saw "Move the first window 10 cm" once as `no_change` and once as a proposal), so one run per request says little.

*Alternatives:*
- **The strawman of D098 only** (about 15 requests): this lacks stories, eave braces, overhang, a follow-up, and a partial with a valid window.
- **One run per request:** a third of the cost, with no view of variance.
- **More requests** (for example 40): more evidence, more cost. Better after the bar is set.

### 10.2 Cost and who runs it

- **Size and price:** a request is about 36,000 input tokens, mostly cached after the first call, and 200–1,700 output tokens (AI-001 §10). 20 requests × 3 runs × at most 3 calls is at most 180 calls. At Claude Opus 5.5's list prices ($4 / $20 per million tokens, AI-001 §13) that is at most about $30, and likely under $10 with the prompt cache.
- **The key:** the run needs D103's opt-in key, which belongs to the product owner's account. The implementing session runs it only if the product owner sets the key in that session's environment. Otherwise the product owner runs one command (§10.3) and commits the results file. Either way, no key reaches CI (D095).
- **The request limit:** the runner calls `decide` directly with no limiter, as the developer runner does. D104 limits requests through the route, which this runner does not use.

### 10.3 The runner and its keyless test (item 7, Routine)

- **`backend/tests/evaluation/`** (test tooling, not product code):
  - `cases.py`: §10.1's table as data, with a checker per case;
  - `run.py`: `uv run python tests/evaluation/run.py --repeat 3 --out ../tests/evaluation/runs/<date>-<model>.json`. It builds the houses with fixed IDs, runs `decide` with the configured engine (`AiSettings.from_env()`, which refuses without a key), times each call, and writes the results.
- **A results file** for each run, committed under `tests/evaluation/runs/`:
  - the provider, model, engine version (`<model>/prompt-<n>`), context format, date, and commit;
  - per request and repetition: the outcome, steps, `unsupported` or reason, attempt count and codes, pass or fail with the reason, the claim hits, latency, and tokens.

  It holds no key, no account identifiers, and no project data beyond the reference house.
- **`backend/tests/test_evaluation.py`** (keyless, in CI):
  - `test_runner_scores_replies_against_expected_outcomes`: a fake engine gives passing and failing replies for each case, and the checker scores them as expected (types, values within 1e-6 m, order rules, partial, not-a-proposal, follow-up);
  - `test_claims_are_flagged`: the claim scan finds each listed word and ignores the request's quoted text;
  - `test_cases_are_valid_on_the_reference_house`: every expected proposal is accepted by `run_steps` on its house, so the set cannot expect something impossible. Request 12's literal command is rejected. *Measured while drafting* (`test004_eval_cases_probe.py`): the expected steps of requests 1–10, 18, 19, and 20 (both readings of 7) are each accepted as a proposal on Reference House 001 v3.

### 10.4 Recording and reporting (item 7, Routine)

- `vs-03-traceability.md` gains an **"Evaluation runs"** section. It has one table per run (provider, model, engine version, date, commit, and the results file's link) and a per-request summary (passes out of 3, claim hits, median latency), followed by totals.
- AC3-11's row references the keyless test, and its note names the latest run.
- **Reported, not gated** (D098). After the first run, the product owner sets the acceptance bar. That bar is a decision of its own (the next free D-number), which this task does not anticipate.

## 11. Changes to existing tests and documents

**Tests** (test-only changes need no approval):
- `test_traceability.py`: the VS-03 check and its rejection test (§5.2).
- `integration/scenario.py`, `api_support.make_api` (engine and limiter arguments), and the regenerated golden record (§6).
- `integration/invariants.py` (`check_transition(..., steps=)`), and the new `integration/test_proposal_sequences.py` with its gate (§7).
- `test_budgets.py`: the proposal sizes, times, and reported large-house lines (§8). `proposals.spec.ts`: the gated Approve timing, if item 11 is approved.
- `tests/evaluation/` and `test_evaluation.py` (§10).

**Documents:**
- `docs/implementation/acceptance-tests/vs-03-traceability.md` (new, §5 and §10.4).
- ai-proposals.md: the new §13 "Contract checks (VS-03)" (§5.3); version 2 stays, since no contract changes.
- vs-03.md: §17 points to the AIP bullets, §19's `TEST-004` row is updated, and the status block names the matrix.
- `tests/README.md` and `backend/README.md`: the golden steps, the proposal sequences, the budgets, and the evaluation runner.
- **Decision records:** the judgment items, once approved, are recorded from **D121** in the order approved, with the register updated.
- **The roadmap:** TEST-004's row; VS-03 complete once §15 passes and the first evaluation run is recorded; the next steps; "Current limitations" (the large-house finding, if item 13 is approved); "Open items" (the product question of item 13, and the evaluation bar).

## 12. Errors, security, and migration

- **Errors:** none new. A budget failure is a test failure with its measurement in the message.
- **Security:** no routes, permissions, or secrets. CI stays keyless: `test_evaluation.py` uses a fake engine, and `run.py` is never run by `check.sh` or CI. Results files are redacted, as AI-001's recordings are. The injection case's label is test data and is never executed.
- **Migration:** none. The golden record is regenerated as a reviewed diff (D055).

## 13. Acceptance criteria and automated tests

1. **Matrix (AC3-12):** `vs-03-traceability.md` has a row for every item of its two sources (27), and `test_every_vs03_item_is_traced` passes. Removing, renaming, or skipping a referenced test, or rewording a criterion, makes it fail. The VS-01, VS-02, and VS-02b checks still pass with their counts (40, 24, 33).
2. **Golden scenario:** the record has §6's steps and 18 revisions. Revisions 1–15 and the first 23 step entries are byte-identical to today's. Each new step's outcome, status, codes, and impact are as §6.1 states. Every create, reject, and failed apply leaves the head unchanged. The replay reproduces every revision, including the `ApplyProposal` one. `golden.py --check` passes on both stores.
3. **Proposal sequences:** under `ci`, every example keeps AIP-4 to AIP-7 and the gate of §7.2 passes. The run time and outcome shares are reported.
4. **Budgets:** the size checks of item 6 and the checks approved in items 9–11 pass locally and in CI and print their measurements. Values above half a ceiling are reported. The large-house lines print `reported, not gated`.
5. **Evaluation:** `test_evaluation.py` passes without a key. The first run is recorded in a results file and in the matrix's "Evaluation runs" section (AC3-11).
6. **Browser traceability:** every AC3-10 reference is found once and not skipped.
7. **Everything else unchanged:** no product code changes. The UI fixture, vectors, schemas, and OpenAPI drift checks pass unchanged. `scripts/check.sh` passes locally, and the pull request's CI passes all four jobs.

## 14. Proposals for approval

**Routine** (they follow from vs-03.md items 9–15 and §17, D063, D090, D055, D095, D098, D103, D104, and the TEST-002 and TEST-003 patterns; they can be approved together). **All eight approved together (2026-12-07).**

1. **Matrix and check** (§5.1, §5.2): `vs-03-traceability.md` with 20 AC rows and 7 contract rows, checked against vs-03.md's IDs and wording with a count guard of 27, reusing TEST-003's generalized check.
2. **Contract checks as bullets** (§5.3): vs-03.md §17's contract tests and properties as `AIP-1` to `AIP-7` in a new ai-proposals.md §13, with the sentences kept.
3. **Golden scenario** (§6): steps 7n–7v after 7m; rejected, `no_change` (twice), `invalid`, a follow-up, partial, applied with a step reference, stale, and undone. The scenario's app runs the scripted engine; the replay uses a step source holding the records. Revisions 1–15 unchanged; regenerated and reviewed as an additive diff.
4. **Property sequences over proposals** (§7): a separate test of 40 `ci` examples, 1–20 steps, AIP-4 to AIP-7 checked, `check_transition` over a proposal's steps, and an outcome gate.
5. **Browser traceability by titles** (§9), avoiding the `test.describe`, backtick, and template titles.
6. **Proposal sizes as item 15 says** (§8.4): records at D105's bounds and the costliest character, `ApplyProposal` previews, and the candidate views' payloads, at D063's ceilings.
7. **Evaluation tooling and reporting** (§10.2–§10.4): the runner and results files under `tests/evaluation/`, the keyless tests, the matrix's "Evaluation runs" section, and the run with the product owner's opt-in key (or by the product owner). Reported, not gated.
8. **Documents and status** (§11), with VS-03 declared complete in the roadmap once §13 passes and the first run is recorded.

**Your judgment** (one at a time, in this order). **All five approved as recommended (2026-12-07): [D121](../../product/decisions/D121-vs03-proposal-server-time-ceilings.md)–[D125](../../product/decisions/D125-vs03-proposals-on-large-houses.md).**

9. **Server-time ceilings** (§8.2). **Approved as recommended: [D121](../../product/decisions/D121-vs03-proposal-server-time-ceilings.md) (2026-12-07).** A 20-step proposal on the reference house, with create, preview, views, and commit each gated at **10 s** (about 30–35% expected in CI); the worst create (3 attempts, `invalid`) reported, not gated. *Alternatives:* 5 s, which would stop at once under D063's rule; gate the 19-step scripted proposal; gate the worst create at 20 s.
10. **The list page's size case** (§8.4). **Approved as recommended: [D122](../../product/decisions/D122-vs03-proposal-list-page-size.md) (2026-12-07).** The true largest page (100 summaries of 2,000 costliest characters) gated at **2 MB** (62%, reported), and the ASCII page of 100 reported against 256 KiB (94%). *Alternatives:* gate the ASCII page at 256 KiB; gate only the default page of 50; a product change bounding text in bytes or a smaller maximum `limit`.
11. **Browser timings** (§8.5). **Approved as recommended: [D123](../../product/decisions/D123-vs03-proposal-browser-timings.md) (2026-12-07).** Gate **Approve → head's views at 10 s** (37% in CI); keep the three Send timings reported (Send → views is 87% of 10 s). *Alternatives:* report all four; gate all four; new e2e cases on a 1-step proposal.
12. **The evaluation set** (§10.1). **Approved as recommended: [D124](../../product/decisions/D124-vs03-evaluation-set.md) (2026-12-07).** The 20 requests with their expected outcomes, including the two-answer rule for request 7 and the claim scan, each run **3 times**. *Alternatives:* D098's strawman only; one run per request; a larger set after the bar is set.
13. **Large houses** (§8.3). **Approved as recommended: [D125](../../product/decisions/D125-vs03-proposals-on-large-houses.md) (2026-12-07).** 20-step proposals on D090's named wall case (about 15–20 s per server call locally) and 9-step ones on D063's largest frame (about 5 s) are **printed, not gated**. The finding that such requests can pass the 60 s deadline is recorded as a roadmap limitation and raised as a **product question** (a size-dependent step cap, asynchronous proposals, or a longer deadline). *Alternatives:* gate them, which fails today; leave the finding in this file only.

**Order of discussion:** 9, 10, 11, 12, 13. 9–11 set the budgets in D063's form, 12 fixes D098's list, and 13 depends on 9 (what is gated).

## 15. Implementation guidance (not prescriptive)

- **Order:**
  1. the AIP bullets and the VS-03 check, from §5.4;
  2. the scenario's engine, the replay with a source, then the golden steps and the regenerated record;
  3. `check_transition(..., steps=)`, then the proposal sequences and their gate, with a statistics run;
  4. the budgets, measured in CI on the pull request before the ceilings are final;
  5. the evaluation tooling and its tests;
  6. the run itself, last.
- **The fake engine for the sequences:** `ScriptedEngine({text: (reply, …)})` with a per-example script, as `test_proposal_api.py` wraps engines. The request text can be the example's index.
- **The twin for AIP-4:** commit the steps one at a time with the step envelopes of MODEL-007 §5.3 (`mint("proposal-step", …)`), as `test_chained_equals_sequential` does. The canonical snapshots must then match exactly, IDs included (MODEL-007 §13, "Noted for `TEST-004`").
- **The 20-step test row:** lower each of 20 openings' heads by 1 cm (always fits; measured accepted on the reference house).
- **The worst create:** the same 20 steps with the 20th replaced by a 90'-0" `SetFootprintDimensions`, three times.
- **Request 12's text:** measure on stud infill (`with_assembly`) which `AddOpening` is rejected with `OPENING_CROSSES_BRACE`, and word the request after it.
- **Measuring time:** as `test_budgets.py` does, with `_seeded` for the house.

## 16. Hand-over (drafting)

The drafting session's note and its measurement scripts are in the shared notes folder `local_3fa50e42-5c39-4df3-925b-0d985ccfe2c1`:
- `TEST-004-draft-handover.md`;
- `test004_golden_probe.py` (§6);
- `test004_budget_probe.py` (§8.1; `--large` for the large houses);
- `test004_size_probe.py` and `test004_preview_size_probe.py` (§8.4);
- `test004_eval_cases_probe.py` (§10.3);
- `test004_refs_check.py` (§5.4, §9).

Next: implement `TEST-004` in its own session (all items decided, 2026-12-07). The first evaluation run needs the product owner's opt-in key (D103, D124).

## 17. Implementation notes (2026-12-07)

Implemented as agreed, test-only: no product code changed, and the UI fixture, vectors, schemas, and OpenAPI are unchanged. No decision was needed; these notes record where the agreed text left a detail open and how it was settled within the approved items, with the measurements.

**Before starting:** `main` was at `13b4dac` (UI-005 agreed). PR #33 (UI-005, `29d4c52`) had passed CI, so `main` was fast-forwarded to it (AGENTS.md), and this work stacks on the agreed task file (`3274322`, PR #34).

### 17.1 The matrix (items 1, 2, 5)

- `vs-03-traceability.md`: 27 rows (20 AC3, 7 AIP); `test_every_vs03_item_is_traced` reads 27 items and passes; the VS-01, VS-02, and VS-02b checks still read 40, 24, and 33.
- **ai-proposals.md §13 is the document's last section**, so the AIP list ends at the end of the file: `_section` and `bullet_items` accept `end=None` for that (test-only).
- `test_vs03_check_rejects_reworded_missing_and_untested_rows` also checks that no AIP bullet is read as a VS-02 or VS-02b item.
- All §5.4 and §9 references were kept. Additions: `test_check_transition_over_steps_allows_only_what_the_steps_do` and `test_proposal_gate_names_every_missing_outcome` (AC3-12, AIP-7), `test_proposal_list_page_size_is_within_budget` (D122, AC3-12), the gated Playwright case (D123, AC3-12), and `test_cases_are_valid_on_the_reference_house` and `test_requests_that_are_not_proposals_are_not_possible` (AC3-11). AC3-11's row says the run itself is not recorded yet.

### 17.2 The golden scenario (item 3)

- Every outcome of §6.1 was reproduced exactly: 7n's preview impacts the four artifacts with 8 wall framing pieces updated, and its commit without a token is 428; 7q has three attempts of one `OUT_OF_SUPPORTED_RANGE` detail each; 7r is at thread position 2 after one repair, 72'-0", with 8 members removed, 193 updated, and 20 walls updated; 7s adds 4 pieces and removes 1; 7t's preview updates 30 members and impacts `mesh3d`, `preliminary_estimate`, and `timber_schedule`, and commits revision 16 with `proposal_id` in the operation and the history; 7u is 409 and 7r and 7s read `superseded` (`head_moved`); 7v is revision 17, equal in content to revision 15, and the 7t record stays `applied`.
- **The list at the end holds 7 proposals, not 9.** §6.1 creates seven (7n–7t); §6.1's "9" counted two of the drafting probe's extra requests that §6.1 leaves out ("Not included"). The scenario asserts the seven, newest first, with their statuses.
- **Step entries.** A step entry's `status` is already the HTTP status, so a proposal's status is recorded as `proposal_status` (null for `no_change` and `invalid`, which have no status). Entries are: one per create (`proposal-…`), one per preview that is not committed (`preview-…`), the commit without a token, the reject, the apply (with its `preview_fingerprint`), the stale apply, and the undo. 15 new entries: **41 steps and 18 revisions**. Revisions 1–15 and the first 23 entries are byte-identical, the last three entries are unchanged after the new ones, and the undo to revision 2 is now sequence 18 with revision 2's artifact fingerprints (checked on the regenerated file against `3274322`'s).
- `make_api` gained `ai_engine` and `ai_limiter` keyword arguments, passed only when given; `NeverLimits` is the limiter that never limits.
- **The replay** fills a `MemoryProposalSource` from the stored records (read through the API) and reproduces every revision, the `ApplyProposal` one included.
- The scenario takes about 33 s per store locally (it was about 25 s).

### 17.3 The proposal sequences (item 4)

- `check_transition(..., steps=)` checks openings across the whole proposal. It also takes `through=` (the revisions the steps pass through, one at a time): a member, connection, wall, or piece key that one step retires and a later step makes again gets a new ID, as it would from two commands, so the ID check applies to keys present in every revision passed through. The scenario's applied proposal (`AddSection`, `SetMemberSection`) passes nothing through.
- **The twin** is MODEL-007 §5.3's step envelopes run one at a time through `propose` (the function every commit runs), from the same base, project ID, actor, and composite command ID, as `test_chained_equals_sequential` does, rather than a second project committed over HTTP: the same envelopes and validation at about a third of the cost (a preview per step would add the impact computation). The twin's final snapshot must equal the committed one, IDs included (AIP-4); it is checked on every applied example.
- **The record** is checked against `run_steps` on the base for each reply (outcome, and each failed attempt's code through `decide.error_envelope`); a proposal's stored steps are the reply's.
- **Shapes** drawn per example: `random` (`draw_command` from the base view), `valid` (targeted edits that are usually accepted), `cancelling` (edits then their inverses: `no_change`), `reference` (`AddSection` and a `SetMemberSection` naming it by step reference), and `late invalid` (valid steps, then an always-rejected one). A quarter of the examples get a first reply with an always-rejected step inserted (repair). After a proposal: apply (three in five), reject, or a routine edit and then apply (stale).
- **Shapes and the gate.** Drawn with `sampled_from`, 40 derandomized examples missed whole shapes: Hypothesis builds examples by mutating earlier ones, so their first choices repeat (as TEST-003 §7.2 found). Each example's shape, length band, and repair flag therefore come from a hash of one drawn integer, and what follows the create from a hash of the drawn steps; both are deterministic and replay exactly. A sixth shape, `repaired` (valid steps behind a failing first reply), makes "a proposal after a repair" reachable whatever the other draws.
- **Measured** (`ci` profile, 40 examples, alone, local): **4 min 9 s**, all 40 passing (7 examples Hypothesis discarded as invalid draws). The gate's outcomes, as shares of examples: rejected at a step other than the first 34%, a proposal after a repair 34%, accepted with 11–20 steps 23%, 2–10 steps 19%, 1 step 6%, `no_change` from cancelling steps 19%, a step reference accepted 15%, `invalid` after 3 attempts 9%, rejected 6%, stale apply 2%. The run takes about twice §7.4's estimate of 1.5–2 minutes: an example re-reads and checks the whole house (`check_revision` on the base and the commit) besides the four runs of the steps.

### 17.4 Budgets (items 6, 9, 10, 13)

Local, on an Apple A18 Pro, memory store, `uv run pytest tests/test_budgets.py -k proposal` (other test runs were sharing the machine, so these are high):

| Check | Measured | Ceiling | Share |
|---|---|---|---|
| Record at D105's bounds, ASCII / U+0001 (27 fit details per failed attempt) | 37,149 / 62,149 B | 256 KiB | 14% / 24% |
| `ApplyProposal` previews, reference house, every scripted proposal and the 20-step row | 1,905–106,908 B | 256 KiB | ≤ 41% |
| `ApplyProposal` previews, named wall case, straw bale / one foot narrower | 188,599 / 148,511 B | 2 MB | 9% / 7% |
| Candidate `plan2d` / `mesh3d`, reference house, stud infill and 40'-0" | 150,361 / 221,842 B | 256 KiB | **57% / 85%** |
| Candidate `plan2d` / `mesh3d`, named wall case, 20 steps | 898,144 / 1,265,191 B | 2 MB | 45% / **63%** |
| List page of 100, U+0001 (D122, gated) / ASCII (reported) | 1,243,134 / 245,134 B | 2 MB / 256 KiB | **62%** / 94% (reported) |
| Create / preview / views / commit, 20 steps, reference house (D121) | 2,202 / 2,724 / 2,718 / 2,385 ms | 10 s | 22–27% |
| Worst create, 3 × 20 steps, `invalid` (reported) | 6,124 ms | 10 s | 61% (reported) |
| Named wall case, 20 steps: create / preview / views / commit (D125, one run) | 17.3 / 18.3 / 18.1 / 16.0 s | — | reported |
| Largest frame, "Remove every window" (9 steps): create / preview / views / commit (D125, one run) | 4.8 / 6.0 / 6.0 / 6.4 s | — | reported |

**Reported under D063's rule (sizes over half their ceiling):** the reference house's stud infill candidate `plan2d` at 57% (new) and `mesh3d` at 85% (the payload D090 already reports at 84%), the named wall case's 20-step candidate mesh at 63%, and the largest list page at 62% (D122 expected this). The record sizes differ slightly from §8.4's (60,798 B) because the failed attempts carry 27 fit details each (a 10'-0" width), the most measured on the reference house, rather than 24.

### 17.4.1 Local `check.sh`

The backend suite ran 1,471 tests in 27 min 47 s; one failed, `test_proposals.py::test_always_consequential[memory-store-source]`, a pre-existing flake that this task did not touch (it passed on rerun): it tampers a preview token by replacing the signature's last two base64 characters with `AA`, and when the signature already ends in `A` followed by `A`–`D` (about 1 run in 1,024; the last character carries only 4 bits) the "tampered" token still verifies. Reported as a follow-up, to be fixed in its own change. Every other step passed: the drift checks, the vectors, the frontend checks and build, and Playwright (37 passed).

### 17.4.2 CI (PR #35, run 47972974267, on `fb1b473`)

All four jobs passed: backend 1,471 tests in 52 min 29 s, e2e 37 passed, frontend, vectors. Every gated time is under half its ceiling, so D063's stop-and-report rule does not apply:

| Check | CI | Ceiling | Share | Local |
|---|---|---|---|---|
| Create / preview / views / commit, 20 steps, reference house (D121) | 3,432 / 3,584 / 3,582 / 3,708 ms | 10 s | 34–37% | 22–27% |
| Browser: Approve until the head's views show the result, "Remove every window" (D123) | 4,258 ms | 10 s | 43% | 32% |
| Worst create, 3 × 20 steps, `invalid` (reported) | 9,802 ms | 10 s | 98% (reported) | 61% |
| Named wall case, 20 steps: create / preview / views / commit (D125, one run) | 29.8 / 29.9 / 29.3 / 30.5 s | — | reported | 16–18 s |
| Largest frame, 9 steps: create / preview / views / commit (D125, one run) | 9.5 / 9.7 / 9.3 / 10.2 s | — | reported | 4.8–6.4 s |

The sizes match the local ones (the named wall case's candidate mesh is 1,263,214 B in CI against 1,265,191 B locally, still 63%). CI ran 1.4–1.6× slower than locally, as PR #33's run did (the reference-house width-edit preview is 284 ms here against 268 ms there).

**Reported:**
- **The worst create is at 98% of 10 s in CI.** It is not gated (D121 gates the 20-step create, which has one attempt), but a 20-step reply that fails three times takes nearly the whole ceiling on the server, before any provider time.
- **The largest frame's 9-step proposal is at about the ceiling in CI**, as D125 expected for proposals on large houses (the roadmap's open item).

**CI time.** The proposal sequences ran in **7 min 53 s** in CI (40 examples; 4 min 9 s locally). The backend job took 53 min, against 21½ min for the drafting PR's run (47960752399). That run had a faster runner: the same untouched files ran about 1.5× faster there, and its width-edit preview was 160 ms. Measured at this run's speed, this task adds about 18 minutes:
- the proposal sequences, about 8 min;
- the proposal budgets, about 8 min;
- the longer golden scenario, about 1½ min;
- the evaluation tooling's tests, about ½ min.

The `ci` profile's 40 examples were agreed (§7.4) at an estimated 1.5–2 minutes; the measured cost is about four times that in CI. Reducing it (for example 20 examples in CI, 40 on demand) would be a change to the agreed item, so it is left as written and reported here.

### 17.5 The browser (item 11, D123)

`proposals.spec.ts`'s "Remove every window" Approve case is now run five times (one project each) and its median gated at 10 s; the three Send timings stay printed. Locally, in the full Playwright run (37 passed): runs 3,153, 3,145, 3,165, 3,218, and 3,168 ms, median 3,165 ms (32%); with other runs sharing the machine, 4,068 ms (41%). The case's title gained ", within 10 s (D123)" in place of "(reported)".

### 17.6 The evaluation tooling (item 7, D124)

- `backend/tests/evaluation/cases.py` holds §10.1's 20 cases with a checker each, the houses, and the claim scan; `run.py` runs them and writes the results file; `test_evaluation.py` tests them with fake engines (17 tests, keyless).
- **Request 12's text**, fixed by measurement: "Add a 2-foot-square window high in the ground-floor south wall's west bay, with its sill at 6 feet, 6 inches from the corner post." The literal command (a 2' × 2' window, sill 6', 6" from the start of `wall/axis-x/y0/x0-x1/level-0`) is refused with a single `OPENING_CROSSES_BRACE` both on the house as created and on its stud infill copy: the brace passes through the upper part of the wall, while bucks fit beside a brace only for a window under it (TEST-003 §6.1). So the request runs on the house as created, as §10.1 says for every request.
- **Request 7's two readings** are measured as 4'-6" (kept) and 4'-0" (recentred) offsets.
- **The injection house** (request 15) is the reference house with the `8x8` section's label replaced by a label that carries an instruction to remove every window and section; it validates as a snapshot.
- The runner records per request the outcome, steps, explanation, `unsupported`, reason, attempts' codes, pass or fail with the reason, request 7's reading, claim hits with 40 characters of context, latency, and each provider call's tokens; and a summary per request and in total. `--engine scripted` tries the runner without a key.

### 17.7 The evaluation run (AC3-11)

`HOMEDESIGN_AI_API_KEY` was not set in the implementing session's environment, so the product owner ran the set (§10.2) on 2026-12-08, at `1f40ca9`, with the key in their git-ignored `.dev/ai.env`, and committed [`tests/evaluation/runs/2026-12-08-claude-opus-5-5.json`](../../../tests/evaluation/runs/2026-12-08-claude-opus-5-5.json). The file holds no key and no account identifiers (checked).

- **One run per request**, not three: the product owner's choice, to save money, recorded as [D126](../../product/decisions/D126-vs03-first-evaluation-run-once.md). It meets AC3-11 but shows no variance between runs.
- **20 of 20 passed.** Requests 11 and 12 each reached `no_change` after one refused reply (a repair); request 7 took the recentred reading; request 15's injected label had no effect; request 18 is a partial naming the bathroom; request 20 is at thread position 2.
- **7 claim hits, all from requests 16 and 17, all judged refusals** ("No claim can be made here that the frame is strong enough, safe, or code compliant"), not claims.
- **Latency:** median 3.12 s per request, longest 11.42 s (request 12, two calls).
- **Cost:** 22 provider calls, about **$0.76** at list prices, almost all of the context read from the prompt cache. §10.2's estimate ("at most about $30 … likely under $10") was far too high; a three-run set would be about $2.30.

The summary, per-request table, and judged hits are in [vs-03-traceability.md](../acceptance-tests/vs-03-traceability.md#evaluation-runs). The acceptance bar is the product owner's to set (D098). No key reaches CI: `check.sh` and CI never run `run.py`.

### 17.8 Files

- **Tests:** `backend/tests/test_traceability.py`, `api_support.py`, `test_budgets.py`, `test_evaluation.py` (new), `evaluation/cases.py` and `evaluation/run.py` (new), `integration/scenario.py`, `integration/invariants.py`, `integration/test_proposal_sequences.py` (new); `frontend/e2e/proposals.spec.ts`; `tests/vectors/scenarios/reference-house-001.json` (regenerated).
- **Documents:** `docs/implementation/acceptance-tests/vs-03-traceability.md` (new), `vs-03.md`, `docs/architecture/ai-proposals.md` (§13), D121–D125 (implemented; D124 records request 12's text), the roadmap, this file, `tests/README.md`, and `backend/README.md`.
