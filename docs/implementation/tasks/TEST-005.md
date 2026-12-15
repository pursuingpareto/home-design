# TEST-005 — VS-04 traceability, the golden scenario's site and alternatives, sequences, budgets, and the evaluation additions

**Status:** Drafted (2026-12-15), for the product owner's review. Routine items 1–9 can be approved together; judgment items 10–17 wait, one at a time (§14).  
**Owner module:** tests and tooling: `backend/tests/`, `frontend/tests/`, `frontend/e2e/`, `tests/vectors/scenarios/`, `tests/evaluation/`, `docs/implementation/acceptance-tests/`. No product code changes.  
**Slice:** VS-04 ([vs-04.md](../acceptance-tests/vs-04.md), agreed 2026-12-09)  
**Depends on:** `SITE-001`, `ANL-001`, `EST-002`, `ENV-001`, `ALT-001`, `UI-006`, and `UI-007`, all done and on `main` at `d2a1a30` (UI-007, PR #61). Merges on its own, with CI passing (vs-04.md §19).  
**Unblocks:** declaring VS-04 complete (AC4-15; AC4-11 once the evaluation run of §10 is recorded)

## 1. Objective

VS-04's behavior is implemented and tested task by task: the backend tests of the seven tasks (`test_site.py`, `test_analysis.py`, `test_estimate_costs.py`, `test_embodied_carbon.py`, `test_alternatives.py`, `test_alternative_api.py`, with VS-04 additions in `test_ai.py`, `test_impact.py`, and the integration invariants), the Vitest files `ui006.test.tsx` and `ui007.test.tsx`, and the Playwright specs `site-and-estimates.spec.ts` and `alternatives.spec.ts`. On `d2a1a30` CI passed every job (run 49621371680). Before VS-04 can be called done, these are missing:

1. **Proof of coverage.** No document maps AC4-01 to AC4-15 to tests (vs-04.md item 18).
2. **The golden scenario's VS-04 steps.** The golden record carries the seven artifacts' fingerprints on every revision, but its app never sets a site, so its `structural_checks` are the no-site checks; it never makes, compares, or chooses an alternative, and never sets targets (§4.3).
3. **Property sequences over alternatives** (AC4-15: "property sequences … run them on D142's test data"). The existing sequences already extend AC2-04's if-and-only-if impact property to `structural_checks` and `embodied_carbon` (ANL-001 §21, ENV-001 §20), but no random sequence makes, compares, or chooses an alternative.
4. **Budgets.** D063's per-payload size check does not include the two new artifacts, and no VS-04 response body or server time is gated (vs-04.md item 18: "D063's per-payload ceilings apply to the new payloads, and the new server and browser flows get time ceilings set from CI measurements with D063's stop-and-report rule").
5. **The evaluation additions** (D140, AC4-11): requests that invite savings claims, and a run of the changed prompt (`proposal-2`), which no evaluation run has used.
6. **Readings raised for the product owner** by UI-006 and UI-007 that bear on what a criterion means (§11), and gaps found while drafting (§4.3).

After this task:
- every VS-04 criterion bullet maps to named tests, and a test enforces the map against vs-04.md's IDs and wording;
- the golden record sets the test site, makes, compares, and chooses alternatives, sets targets, and removes the site, all on D142's test data;
- random alternatives are made, compared, and chosen against D139's invariant and the whole-house invariants;
- the two new artifacts and VS-04's response bodies are budgeted, and VS-04's server and browser times are gated or reported in the form §8 settles;
- the evaluation set has the savings-claim requests, and a run of `proposal-2` is recorded;
- VS-04 is complete by its own acceptance criteria.

## 2. Inputs and governing documents

- **Acceptance criteria:** [vs-04.md](../acceptance-tests/vs-04.md) §17 (AC4-01 to AC4-15), §19 (the `TEST-005` row), and routine item 18 (§7): "A separate `vs-04-traceability.md`, one row per criterion bullet, checked against this file's IDs and wording, as D063, D090, and vs-03.md item 15 set; the earlier matrices stay enforced. D063's per-payload ceilings apply to the new payloads, and the new server and browser flows get time ceilings set from CI measurements with D063's stop-and-report rule."
- **Decisions:** [D128](../../product/decisions/D128-vs04-slice-boundary.md)–[D182](../../product/decisions/D182-details-tabs-keep-sign-in.md); in particular [D140](../../product/decisions/D140-vs04-ai-and-ready-made-alternatives.md) ("The evaluation set (D124) gains requests that invite such claims"; "the new evaluation requests' exact wording and expected outcomes (`TEST-005`)"), [D142](../../product/decisions/D142-vs04-inputs-for-reference-house-and-tests.md) (complete on marked test data), and the budget and evaluation decisions [D063](../../product/decisions/D063-vs02-traceability-and-budgets.md), [D090](../../product/decisions/D090-vs02b-budgets-and-named-wall-case.md), [D098](../../product/decisions/D098-vs03-ai-quality-acceptance.md), [D121](../../product/decisions/D121-vs03-proposal-server-time-ceilings.md)–[D126](../../product/decisions/D126-vs03-first-evaluation-run-once.md), [D157](../../product/decisions/D157-property-sequences-unchanged.md), and [D158](../../product/decisions/D158-budgets-stay-on-pull-requests.md).
- **The pattern this task follows:** [TEST-004](TEST-004.md) and [vs-03-traceability.md](../acceptance-tests/vs-03-traceability.md), `backend/tests/test_traceability.py`, `test_budgets.py`, and `integration/` (`scenario.py`, `invariants.py`, `test_sequences.py`, `test_proposal_sequences.py`).
- **What each VS-04 task left for this one:** [SITE-001](SITE-001.md) §14 (last paragraph) and §18; [ANL-001](ANL-001.md) §17 and §21 (the payload size note); [EST-002](EST-002.md) §17 and §21; [ENV-001](ENV-001.md) §16 and §20 (the departure); [ALT-001](ALT-001.md) §13, §14, §16 item 15, and §20; [UI-006](UI-006.md) §15, §18, and §21; [UI-007](UI-007.md) §15, §16, §19, and §22.

## 3. Scope

**In scope**

- The VS-04 traceability matrix and its check (§5).
- The golden scenario's VS-04 steps and the regenerated record (§6).
- Property sequences over alternatives (§7).
- Size and time budgets for the new payloads, bodies, and flows (§8).
- How the browser tests trace AC4-14 and the browser parts of other criteria (§9).
- The evaluation additions and a recorded run (§10).
- The readings raised for the product owner that bear on the criteria (§11).
- Documents and status (§12).

**Non-goals**

- Any product behavior, route, payload, command, validation rule, prompt, or table row. If a test exposes a defect, it is reported and fixed in its own change. (Item 14's alternative, rewording a served text, would be such a change.)
- The real data (the ASCE license, AWC's permission, sourced prices and carbon factors): the product owner's, and not needed for VS-04 (D142).
- The evaluation's acceptance bar (D098: the product owner's, as a decision of its own).
- Performance work: a ceiling that cannot be met is reported, not fixed here.
- Tracing task-file acceptance lists row by row: the matrix traces vs-04.md §17, as TEST-002 to TEST-004 did.

## 4. Where VS-04 stands (read and measured while drafting)

On `d2a1a30`. CI figures come from PR #61's run 49621371680 (all nine jobs passed); local figures are the task files' own.

### 4.1 Already in place

- **Every criterion bullet has candidate tests** among the task files' tests (§5.3). All **188** candidate references of §5.3 and §9 were checked with `test_traceability.reference_exists` while drafting, and every one passes (the script, `test005_refs_check.py`, is in the hand-over folder, §16).
- **The criteria parse:** `criteria_items("implementation/acceptance-tests/vs-04.md", "## 17.", "## 18.", "AC4-")` reads **23 items**: AC4-01.1–3, 02.1–2, 03.1–4, 04, 05, 06, 07, 08.1–3, 09, 10, 11, 12, 13, 14, 15.
- **The invariants already cover the new artifacts:** `integration/invariants.py` checks `structural_checks` and `embodied_carbon` on every step of the command sequences and the golden scenario (AC2-04's if-and-only-if impact, a fresh build byte for byte, the carbon's gating and no net field; ANL-001 §21, ENV-001 §20), and `test_budgets.py`'s preview and commit timings already derive all seven artifacts (`impacted_artifacts == 7`).
- **Browser:** `ui006.test.tsx` (48 cases, one `describe` per UI-006 §18 test, titled "UI-006 test N: …") and `ui007.test.tsx` (60 cases, "UI-007 test N: …"); one Playwright case each in `site-and-estimates.spec.ts` and `alternatives.spec.ts`, both titled "AC4-14: …", against the dev server with the stand-ins and the test tables; both fail on any request leaving the test servers.

### 4.2 CI against local

| Measurement | Local (task file) | CI, run 49621371680 |
|---|---|---|
| ALT-001: the comparison, three alternatives of 20 `SetOpening` steps (one run, `backend-tests` job, not gated) | 5.6 s | **7.43 s** |
| UI-007: Compare with the two ready-made alternatives until the table renders | 1,372 ms | 2,393 ms |
| UI-007: Append a routine step until the views and the cost summary update | 2,272 ms | 3,601 ms |
| UI-007: Choose until the head's views reload | 2,443 ms | 2,796 ms |
| UI-006: Use this spot until the checks show their new summary | 620 ms | 703 ms |
| UI-006: Save prices until the cost summary updates | 536 ms | 871 ms |
| UI-006: Opening the checks Details page until it renders | 794 ms | 1,667 ms |
| `structural_checks`, Reference House 001 at D142's test site | 123,404 B (47% of 256 KiB) | not printed by any check |
| `structural_checks`, the same house at 6/12 (two unbalanced cases) | 157,152 B (60%) | not printed |
| `structural_checks`, D063's largest frame | 438,726 B (22% of 2 MB) | not printed |

Each browser timing is one run of one flow (the e2e cases measure each once).

**Not VS-04's, but seen in the same run:** UI-005's reported "Send until its views show" for "Remove every window" took **11,209 ms** in CI, over D063's 10 s; TEST-004 measured 8.7 s (§4.2 there). It is reported, not gated (D123), so CI passed. The proposal previews now derive seven artifacts, not five. §15 reports it; it is not a VS-04 criterion.

### 4.3 Gaps found

- **No matrix and no VS-04 check** in `test_traceability.py` (§5).
- **The golden scenario has no site, no alternative, and no targets** (§6). Its app builds the site lookup from the environment (`none` in tests; `api_support.make_api` takes `site_lookup=`).
- **`test_budgets.payload_sizes` measures five payloads** (`plan2d`, `mesh3d`, the two schedules, the estimate), not `structural_checks` or `embodied_carbon`. ANL-001's `test_payload_sizes_stay_within_half_of_d063s_ceilings` asserts the reference house only, at half the ceiling, and prints nothing CI shows. So D063's ceilings are not yet applied to the new payloads, as item 18 asks (§8.1).
- **No VS-04 response body is size-checked**: the comparison, alternative records and their list, `ApplyAlternative`'s preview, an alternative's candidate views and artifacts, and the data readiness list (§8.2).
- **The comparison's time is printed by `test_alternatives.py`, not by `test_budgets.py`,** so it runs in the shared `backend-tests` job rather than on the budgets' quiet runner (D158), as one run rather than a median of five (§8.3).
- **No property sequence makes an alternative** (§7). ALT-001's `test_same_figures_over_a_command_sequence` checks D139's invariant over one fixed five-step sequence.
- **No evaluation request invites a savings claim, and `proposal-2` was never evaluated:** run 1 ([2026-12-08](../../../tests/evaluation/runs/2026-12-08-claude-opus-5-5.json)) is `claude-opus-5-5/prompt-1`; ALT-001 changed the prompt to `proposal-2` (§10).
- **One `describe` title cannot be read by the check:** `describe("UI-007 test 9: \"lowest\" (AC4-08)", …)` has escaped quotes, which `_title_exists`' literal match does not find. The matrix uses the `it` titles inside it (§9); the title stays as it is.

## 5. The VS-04 traceability matrix (items 1 and 2)

### 5.1 Form (item 1, Routine; vs-04.md item 18 and D063)

A new document, `docs/implementation/acceptance-tests/vs-04-traceability.md`, beside the VS-01, VS-02, VS-02b, and VS-03 matrices, which stay enforced (AC4-13).

- **AC rows,** one per criterion bullet of vs-04.md §17, numbered in order: **23 rows** (§4.1). AC4-15 is the traceability criterion itself, traced as AC3-12 was.
- **No contract rows.** Unlike vs-03.md §17, vs-04.md has no separate list of contract checks: its routine items 11–15 (wording, unsupported lists, cited inputs, hand calculations, selectors) are carried inside AC4-01 to AC4-06 and AC4-12, so tracing the 23 bullets traces them. Adding a VS-04 contract list to an architecture document would add requirements this task does not have.
- Reference forms, `N/A —` rows, and `[quarantined: <issue>]` are the earlier matrices'.
- **An "Evaluation runs" section** after the table (§10.4), which the check does not parse; it continues vs-03-traceability.md's.

### 5.2 The check (item 1, Routine; test-only)

`test_traceability.py` gains `test_every_vs04_item_is_traced` and `test_vs04_check_rejects_reworded_missing_and_untested_rows`, reusing the generalized functions:

- **Source:** `criteria_items("implementation/acceptance-tests/vs-04.md", "## 17.", "## 18.", "AC4-")`.
- **A count guard** of 23.
- **`ROW_PATTERNS["vs04"]`:** `AC4-\d\d(?:\.\d+)?`.
- **The rejection test:** rewording, whitespace, a missing row, an untested row, and a renamed reference, as for VS-03; and no AC4 row is read as an item of an earlier slice.

### 5.3 First draft of the rows

Candidate tests; **every reference was checked with `reference_exists` while drafting.** References marked *(new)* are this task's.

- `GOLDEN` is `integration/test_reference_house.py::test_reference_house_scenario_matches_golden`; `SEQ` is `integration/test_sequences.py::test_random_command_sequences_keep_every_invariant`; `SEQ-A` is the new `integration/test_alternative_sequences.py::test_random_alternatives_keep_every_invariant` (§7).
- `U6 ›` is `frontend/tests/ui006.test.tsx ›`, `U7 ›` is `frontend/tests/ui007.test.tsx ›`; `E6 ›` is `frontend/e2e/site-and-estimates.spec.ts › AC4-14: set the site on the map, read the checks, cost, and carbon, enter overrides, and remove the site`, and `E7 ›` is `frontend/e2e/alternatives.spec.ts › AC4-14: targets, ready-made alternatives, the comparison, editing, Show in views, choosing, recreating, and undo`.
- Backend paths are shortened to the file under `backend/tests/`.

| ID | Criterion (short) | Candidate tests |
|---|---|---|
| AC4-01.1 | ASCE 7-22 gravity loads from the site | `test_analysis.py::test_shared_values`, `::test_combinations_and_load_duration`, `::test_minimum_snow_only_below_15_degrees_and_unbalanced_only_in_its_range`, `::test_unbalanced_snow_at_six_twelve`, `test_site.py::test_set_read_replace`, `::test_standin_rows`, `::test_conversion`, `U6 › shows a found snow load as reported with kPa, the elevation, test values, and the location only under Show location`, `E6`, `GOLDEN` *(the site steps, §6)* |
| AC4-01.2 | Coordinates nowhere else; derived values recorded | `test_site.py::test_coordinates_values_and_token_appear_nowhere_else`, `::test_site_inputs_hold_no_coordinate`, `::test_reprs_hide_coordinates_and_token`, `::test_the_ai_context_holds_no_site`, `::test_import_boundary`, `test_analysis.py::test_no_log_line`, `::test_the_derivation`, `::test_the_elevation_is_recorded_never_used`, `U6 › keeps sentinel coordinates out of the URL, storage, the console, and every request URL`, `U6 › shows the checks' recorded site values on the details page, never the coordinates`, `GOLDEN` *(no coordinate in the record, §6.2)* |
| AC4-01.3 | No site, lookup, or design values: "Missing information"; case study "Not checked" | `test_analysis.py::test_site_states`, `::test_site_states_on_the_reference_house`, `::test_another_standard_or_risk_category_is_not_checked`, `::test_real_design_values_make_every_checked_member_missing_information`, `test_site.py::test_none_providers_are_not_configured_and_make_no_call`, `::test_asce_adapter`, `U6 › says no site, with Set the site`, `U6 › words a case study and Alaska, with no Try again`, `U6 › says not configured with no Try again` |
| AC4-02.1 | Joists, beams, purlins, rafters, posts per NDS 2024 | `test_analysis.py::test_joist`, `::test_bending_members`, `::test_beam_and_purlin_figures`, `::test_rafter`, `::test_tie_and_posts`, `::test_size_classes`, `::test_every_member_has_exactly_one_result`, `::test_lowest_grade_and_a_set_grade`, `::test_every_check_names_its_combination_and_cd` |
| AC4-02.2 | Hand calculations reproduced | `test_analysis.py::test_joist`, `::test_bending_members`, `::test_beam_and_purlin_figures`, `::test_rafter`, `::test_tie_and_posts`, `::test_expected_summary`, `::test_unbalanced_snow_at_six_twelve` |
| AC4-03.1 | Four words, counts, no verdict, the notice | `test_analysis.py::test_expected_summary`, `::test_wording`, `U6 › shows the server's text, the four counts in D134's words, the notice, and what was not checked`, `U6 › lists 193 members with the filter's counts`, `U6 › Show them selects every over-capacity member, with a banner, and Clear clears` |
| AC4-03.2 | The detailed view's content | `test_analysis.py::test_every_check_names_its_combination_and_cd`, `::test_payload_validates_against_the_committed_openapi_document`, `U6 › shows the basis, assumptions, not checked, each calculation's checks with ratios, and the notice at both ends`, `E6` |
| AC4-03.3 | Preliminary, false claims, no forbidden word or code claim | `test_analysis.py::test_wording`, `::test_envelope_and_manifest`, `test_estimate_costs.py::test_payload_never_claims_a_quote_or_a_saving`, `::test_envelope_generator_version_and_warnings`, `test_embodied_carbon.py::test_the_payload_never_praises_itself`, `::test_envelope_generator_and_test_values`, `U6 › uses none of the forbidden words anywhere in the workspace or the pages`, `U7 › uses none of the forbidden words in the panel, the targets editor, the comparison, the alternative's route, its Details pages, or What's missing` (with item 14's reading) |
| AC4-03.4 | What was not checked, with reasons | `test_analysis.py::test_the_not_checked_list_is_always_present`, `::test_no_purlins_and_unsupported_layouts`, `::test_members_outside_the_method_or_without_a_species`, `U6 › shows the server's text, the four counts in D134's words, the notice, and what was not checked` |
| AC4-04 | Cost by category, gated, labeled | `test_estimate_costs.py::test_case_a_no_overrides`, `::test_case_b_subcontractors_excluded`, `::test_case_c_your_price_for_beams`, `::test_case_d_labor_excluded`, `::test_stud_infill_case_b`, `::test_override_then_table_then_missing_per_part`, `::test_each_allowance_entered_excluded_from_the_table_and_missing`, `::test_contingency_only_on_a_complete_subtotal`, `::test_coverage_statuses_and_totals`, `::test_scope_label_in_every_payload`, `U6 › shows a complete estimate, excluded categories with reasons, and your price on the page`, `U6 › shows partial with no sum and the missing list, and unavailable as not configured`, `E6` |
| AC4-05 | Embodied carbon, stored beside, gated, labeled | `test_embodied_carbon.py::test_case_a_straw_bale_no_overrides`, `::test_case_b_your_factor_for_straw`, `::test_stud_infill`, `::test_override_then_table_then_missing_per_part`, `::test_stored_carbon_is_never_netted`, `::test_stored_carbon_is_gated_separately`, `::test_boundary_label_and_assumptions_in_every_payload`, `U6 › shows a complete total, and the stored carbon in its own element, never in the total's sentence`, `U6 › shows partial with what is missing, unavailable, and your factor on the page` |
| AC4-06 | Cited rows; never 0; inputs stale exactly their readers, no revision | `test_estimate_costs.py::test_the_real_table_has_no_labor_and_cites_every_row`, `::test_an_all_zero_book_is_a_price_not_missing`, `::test_a_table_switch_stales_only_the_estimate`, `::test_new_overrides_stale_only_the_estimate`, `test_embodied_carbon.py::test_every_real_row_cites_a_source_a_date_and_a_region`, `::test_a_stated_zero_is_known_not_missing`, `::test_a_carbon_book_stales_only_embodied_carbon`, `::test_a_new_carbon_table_version_stales_only_embodied_carbon`, `::test_the_setting_switch_stales_the_estimate_and_embodied_carbon`, `::test_the_selection_holds_exactly_what_the_builder_reads`, `test_analysis.py::test_the_real_tables`, `::test_staleness_on_site_and_table_changes`, `::test_what_changes_the_selection`, `test_site.py::test_setting_replacing_and_deleting_create_no_revision`, `test_alternatives.py::test_targets_stale_nothing`, `SEQ`, `U6 › never shows unknown as 0 (D075)`, `U6 › saves, re-reads only the estimate, and creates no revision`, `U6 › saves and re-reads only the carbon`, `U7 › saves each optional field by its body path, re-reads nothing in the workspace, and creates no revision`, `GOLDEN` *(site set and removed: no revision, only the checks stale, §6)* |
| AC4-07 | Built, kept, or ready-made; steps as if sent alone; head unchanged | `test_alternatives.py::test_step_preview_equals_propose_on_the_candidate`, `::test_append_validates_refuses_and_writes_only_records`, `::test_twenty_one_steps_are_refused`, `::test_keeping_a_proposal`, `::test_ready_made_offers`, `::test_comparison_writes_nothing`, `::test_idempotent_create_append_remove_recreate`, `test_alternative_api.py::test_the_routes_end_to_end`, `U7 › words each status with its buttons, and the origins`, `U7 › creates it in one click with the offer's kind and a fresh key, and sends no steps`, `U7 › keeps an open card's proposal with its ID and no label; the card then reads Kept, with Open it and no Approve or Reject`, `U7 › appends a routine command at once, with no preview and no commit`, `U7 › previews a consequential command on the candidate, with Add to alternative, and appends on confirm`, `U7 › lands a step's rejection on the editor's field`, `E7`, `GOLDEN`, `SEQ-A` |
| AC4-08.1 | Up to four columns, D139's rows, a detailed view | `test_alternatives.py::test_hand_calculations_columns`, `::test_comparison_refusals`, `::test_limit_and_statuses`, `U7 › shows every row in D139's order for each column, with ALT-001 §14's figures`, `U7 › keeps stored carbon on its own row, never in the carbon cell, and shows no net figure`, `U7 › shows a partial cost with no sum`, `U7 › reads the candidate's artifact at the version, with the header`, `E7`, `GOLDEN` |
| AC4-08.2 | Figures equal the chosen revision's | `test_alternatives.py::test_same_figures_as_the_chosen_revision`, `::test_same_figures_over_a_command_sequence`, `::test_references_and_ids_everywhere`, `GOLDEN`, `SEQ-A` |
| AC4-08.3 | "Lowest" only when true; over-capacity flag | `test_alternatives.py::test_lowest_property`, `::test_current_and_b_only`, `::test_other_states_no_book_no_site`, `U7 › says the ranges overlap, with no column header saying Lowest`, `U7 › names the lowest column, with its over-capacity flag beside it`, `U7 › words lowest without over capacity, missing information, and nothing with one column`, `U7 › flags over capacity in text, and shows TEST_VALUES as served`, `SEQ-A` |
| AC4-09 | One revision and operation after preview; only on its base; recreate; undo | `test_alternatives.py::test_choosing`, `::test_choosing_refusals`, `::test_a_noop_alternative_commits_as_a_noop`, `::test_choosing_b_then_recreating_a`, `::test_recreate_is_all_or_nothing`, `::test_classification_table`, `U7 › previews ApplyAlternative with the version shown, lists the changes, and commits with the token; Undo previews UndoToRevision`, `U7 › re-reads with the out-of-date sentence on REVISION_CONFLICT`, `U7 › names a refused recreate's change in words, and saves nothing`, `E7`, `GOLDEN`, `SEQ-A` |
| AC4-10 | Targets compared, never enforced | `test_alternatives.py::test_hand_calculations_targets`, `::test_target_words_at_each_boundary`, `::test_targets_validation`, `::test_targets_stale_nothing`, `U7 › converts dollars, tonnes, and an imperial U-value exactly`, `U7 › saves each optional field by its body path, re-reads nothing in the workspace, and creates no revision`, `U7 › states each set target in D141's four words per column, with the values once in the row name`, `E7`, `GOLDEN` |
| AC4-11 | The AI sees none of it; never claims a saving or a check result | `test_ai.py::test_context_never_holds_the_price_book_actor_token_or_other_projects`, `::test_the_ai_never_imports_the_price_tables`, `test_site.py::test_the_ai_context_holds_no_site`, `test_alternatives.py::test_the_context_holds_no_alternative_or_target`, `::test_the_ai_imports_none_of_alternatives_targets_comparison_readiness`, `::test_the_prompt_forbids_savings_claims`, `test_evaluation.py::test_claims_are_flagged` (extended, §10.3), `test_evaluation.py::test_savings_requests_are_scored` *(new, §10.3)*; plus the recorded run (§10.4) |
| AC4-12 | Every figure names its inputs; the chosen revision names the alternative; data readiness | `test_analysis.py::test_the_derivation`, `test_estimate_costs.py::test_external_inputs_are_the_identities_only`, `test_embodied_carbon.py::test_external_inputs_are_the_identities_only`, `test_alternatives.py::test_choosing`, `::test_data_readiness_on_the_test_data`, `::test_data_readiness_items_follow_the_artifacts`, `::test_data_readiness_fixture_on_the_real_tables`, `U7 › marks the revision in the history with the alternative's label`, `U7 › shows What's missing on the test data (empty) and the real tables (52 items), with no coordinate`, `GOLDEN` |
| AC4-13 | Earlier slices still hold | `test_traceability.py::test_every_vs01_item_is_traced`, `::test_every_vs02_item_is_traced`, `::test_every_vs02b_item_is_traced`, `::test_every_vs03_item_is_traced`, `test_api.py::test_ui_fixtures_are_current`, `test_fixture.py::test_committed_schema_is_current`, `GOLDEN`, `integration/test_proposal_sequences.py::test_random_proposals_keep_every_invariant` (with item 16's reading for the browser) |
| AC4-14 | Browser | §9 |
| AC4-15 | Traceability; golden, sequences, budgets, CI on test data with the stand-in | `test_traceability.py::test_every_vs04_item_is_traced` *(new)*, `::test_vs04_check_rejects_reworded_missing_and_untested_rows` *(new)*, `GOLDEN`, `SEQ`, `SEQ-A`, `test_budgets.py::test_payload_sizes_are_within_budget` (with the new artifacts, §8.1), `test_budgets.py::test_vs04_body_sizes_are_within_budget` *(new, §8.2)*, `test_budgets.py::test_vs04_times` *(new, the form item 10 settles)* |

The implementation confirms each reference, adds the new tests, and may replace a candidate with a better one.

## 6. The golden scenario's VS-04 steps (item 3, Routine)

### 6.1 Where, and why there

The new steps are inserted **after step 7v (`undo-posts-10x10`) and before step 8 (`retry-beam-10x12`)**, as TEST-002 to TEST-004 inserted theirs. The record's revisions 1–17 and its first 38 step entries then stay byte-identical, and the final undo to revision 2 crosses the new revisions.

The steps run on the scenario's app with the **site-load stand-ins** (`make_api(site_lookup=…)` with the stand-in providers, AC4-15's "recorded site-load stand-in") and the test tables, which the tests already default to.

**The site is removed before step 8, and no carbon book is set.** A site or a carbon book is an external input, not a revision (AC4-06). If either were left in place, the last revision's `structural_checks` or `embodied_carbon` fingerprint would differ from revision 2's, and the scenario's existing assertion that the undo to revision 2 has revision 2's artifact fingerprints would no longer hold. Carbon-book overrides are covered by ENV-001's tests and UI-006's e2e (AC4-05, AC4-06). Targets stale nothing, so they may stay.

### 6.2 New steps (outcomes to be measured)

The house after 7v is the golden house: 76' × 24', four X bays, stud infill, revision 17. ALT-001 §14's figures are for Reference House 001 as created, so **none of them apply here**; this draft did not run the scenario, and the implementation records what each step gives (the record is a reviewed diff, D055). What each step must show is fixed:

| Step | Action | Must show |
|---|---|---|
| 7w `site-test-site` | `PUT …/site` at D142's test site (stand-ins) | 200; no revision, operation, or head change; only `structural_checks` stale; on read, the checks name the site's derived values and no coordinate (AC4-01, AC4-06) |
| 7x `targets` | `PUT …/targets` with a budget, a carbon target, and a U-value target | 200; no revision; nothing stale (AC4-10) |
| 7y `ready-made-offers` | `GET` the offers | The offers the server computes for this house: on stud infill, `other_wall_assembly` (to straw bale) and `engineered_connections` (ALT-001 §5.5); measured in implementation |
| 7z `alternative-a` / `alternative-b` | Create both ready-made alternatives, with fixed request keys (UUIDv5 under the scenario's namespace, so IDs are fixed) | 201 each; head unchanged (AC4-07) |
| 7aa `alternative-c` | Create a user alternative, append one routine and one consequential step, then remove the last step | Each append validated as if sent alone; a step referring to a record created by an earlier step stored with `{"created_by_step": j}` if the chosen steps have one; head unchanged |
| 7ab `compare` | `GET …/comparison` of the current design, A, B, and C | Four columns; each figure as derived; "lowest" and the targets' words as the server gives them; the comparison body's fingerprint recorded (AC4-08, AC4-10) |
| 7ac `preview-choose-b` / `choose-b` | Preview, then commit `ApplyAlternative` B with the token | **Revision 18**, `command_type` `ApplyAlternative`, `alternative_id` in the operation and the history; its seven artifacts' fingerprints equal B's column in 7ab (AC4-08.2, AC4-09, AC4-12) |
| 7ad `choose-a-stale` | `ApplyAlternative` A | **409 `REVISION_CONFLICT`**; A and C read `out_of_date` (AC4-09) |
| 7ae `recreate-a` | Recreate A on revision 18 | A new alternative with A's steps, or a refusal naming the failing step (D171); either is recorded |
| 7af `undo-choose-b` | `UndoToRevision` to 17 | **Revision 19**, content equal to revision 17 (AC4-09) |
| 7ag `site-removed` | `DELETE …/site` | 204; no revision; only `structural_checks` stale; read again, they are the no-site checks of revision 19 (AC4-01.3, AC4-06) |

Then step 8 (retry, conflict) and step 9 (the undo to revision 2, now **revision 20**), and step 10 (the replay).

**Assertions added to the scenario:**
- every site, target, alternative, and comparison request leaves the head, revisions, and operations unchanged (`assert_unchanged`), and stales exactly the artifacts §6.2 names;
- 7ac: `check_revision`, `check_transition` (with the alternative's steps), and `check_impact` on revision 18, and the byte-identity of its artifacts with B's column;
- 7ad: the 409 and the derived statuses; 7af: content equal to revision 17;
- no step entry, request, or response in the record holds the site's coordinates (AC4-01.2; the record is a file in the repository).

### 6.3 The golden record (D055)

- **Revisions:** 18 → 20. Revisions 1–17 are byte-identical. The final undo moves from sequence 18 to 20, with revision 2's artifact fingerprints.
- **Steps:** each site, target, alternative, comparison, preview, choose, recreate, and undo request is a step entry, with `alternative_id` and `version` where it applies, and a `comparison_fingerprint` (the canonical fingerprint of the comparison body) where it is read.
- **Not changed:** the UI fixture, `vectors.json`, the schemas, and OpenAPI.
- **The replay** (step 10) needs a step source holding the alternatives' steps, as TEST-004 §6.3 did for proposals: the fresh service is given a `StoreAlternativeSource` (or an equivalent in-memory source) holding each chosen alternative's version, so the replayed `ApplyAlternative` reproduces revision 18. *To check in implementation:* whether `Scenario.replay` fails without it, as it did for `ApplyProposal`.

The diff is reviewed as additive: 41 step entries today; the first 38 stay byte-identical and the last three follow the new ones.

## 7. Property sequences over alternatives (item 4, Routine in form; item 13 sets the count)

AC4-15 asks for property sequences on D142's test data. The existing command sequences already cover the new artifacts (§4.1); what no sequence covers is alternatives.

### 7.1 Shape

A new `integration/test_alternative_sequences.py`, separate from `test_sequences.py` and `test_proposal_sequences.py`, so their derandomized draws and gates do not change (D157; TEST-002 §17). Each example, on Reference House 001 with the test tables, the stand-in site, and ALT-001 §14's price book:

1. makes one to three alternatives (D169's limit): ready-made, or built by appending 1 to 20 steps drawn from `test_sequences.draw_command` (`draw_targeted` included), each appended as if sent alone; a drawn share removes the last step;
2. checks every refused append against the same command proposed alone on the candidate (the step preview equals `propose`, AC4-07), and that the head is unchanged throughout (`assert_unchanged`);
3. compares the current design and the open alternatives, and checks: "lowest" only when every figure is complete and strictly not overlapping; the over-capacity flag where a column has an over-capacity member; the targets' words at their boundaries (AC4-08.3, AC4-10);
4. chooses one alternative (drawn), with its preview and token, and checks that each of the seven artifacts' fingerprints of the new revision equals its column's (AC4-08.2), then `check_revision`, `check_impact`, and `check_transition` with the alternative's steps (TEST-004 §7.3's `steps=` and `through=`);
5. checks that the others read `out_of_date`, that choosing one of them is `REVISION_CONFLICT`, and that recreating one stores all its steps or nothing (D171);
6. undoes the choice and checks the content equals the base's (AC4-09).

### 7.2 Outcome gate

Under the `ci` profile, a gate in the form of TEST-002 §7 requires each at least once: a ready-made alternative; a built one of 1 step, of 2–10, and of 11–20; a refused append; a removed last step; a comparison with `lowest`, one with `ranges_overlap`, and one with `missing_information`; a chosen alternative; a stale choice; a recreate stored and a recreate refused. Targeted draws reach what the random draw misses, as TEST-003 §17 and TEST-004 §17.3 found necessary (shape from a hash of one drawn integer).

### 7.3 Cost

From ALT-001 §20 and §4.2: a comparison with three 20-step alternatives costs 5.6 s locally and 7.4 s in CI; a 20-step choice costs about D121's 3 s in CI. An example of three alternatives of mean length 6 then costs about 3–6 s in CI; **40 examples about 3–4 minutes**, and 20 about half that. This is a new test, so D157 (which kept the existing sequences at 40) does not set its count; item 13 does. It runs in the `backend-proposals` job beside the proposal sequences, or in a job of its own if the measured time warrants it (TEST-006's split).

## 8. Budgets (items 5, 9, 10, 11, 12)

No product document sets a size or time target (D063). vs-04.md item 18 applies D063's per-payload ceilings to the new payloads and asks for time ceilings set from CI measurements with D063's stop-and-report rule. Measured as `test_budgets.py` does: canonical bytes; in-process times, median of 5 after one untimed warm-up, memory store, on the budgets' own runner (D158).

### 8.1 The new artifacts in D063's cases (item 5, Routine)

`payload_sizes` gains `structural_checks` (at D142's test site, with the test tables) and `embodied_carbon` (the test table), for each of D063's and D090's six named cases, at their existing ceilings (256 KiB for the reference house and its stud infill copy, 2 MB for the largest frame and the named wall case). This is item 18 as written; nothing new is chosen. Known: the reference house's checks are 47%, the largest frame's 22% (ANL-001 §21); the named wall case and the carbon payloads are measured in implementation, and any over half is reported (D063). The reference house at 6/12 is item 11.

### 8.2 VS-04 response bodies (item 5, Routine)

Gated in a new `test_vs04_body_sizes_are_within_budget`, applying D063's ceilings per body as TEST-004 item 6 did for proposals: on the reference house at 256 KiB, and on the named wall case at 2 MB:

- **the comparison** with three alternatives (the largest D169 allows), each of 20 steps;
- **an alternative record** at its bounds: an 80-character label in the costliest character D113 allows, 20 steps;
- **the alternatives list** (at most three open, plus out-of-date and closed ones; the largest page the route serves);
- **`ApplyAlternative`'s preview** for ALT-001 §14's A and B, and for a 20-step alternative;
- **an alternative's candidate views and artifacts,** per payload;
- **the data readiness list** on the real tables (ALT-001's pinned 52-item fixture).

None of these was measured while drafting; each case prints its bytes, and any over half is reported.

### 8.3 Server times (item 10, **Your judgment**)

| Check (in-process, memory store, test data) | Ceiling recommended | Basis |
|---|---|---|
| The comparison: current design and three alternatives of 20 `SetOpening` steps (D169 × D092's largest), reference house | **30 s** | Three of D121's 20-step chains, each gated at 10 s: 3 × D121, no new principle. 7.4 s in CI (one run, shared job) is about 25% |
| `ApplyAlternative` preview and commit, 20 steps, reference house | **10 s** (D121) | The same step execution as `ApplyProposal` (MODEL-007's), about 3 s in CI |
| Append the 20th step to an alternative (validates the 19 before it) | **10 s** (D121) | One chain of 20 |
| The comparison of the two ready-made alternatives (ALT-001 §14's A and B) | reported | What UI-007's Compare measures in the browser |
| Site set with the stand-ins; deriving `structural_checks` and `embodied_carbon` | reported | 2 ms, 80 ms, 28 ms locally (UI-006 §14); D063's preview and commit ceilings already include both artifacts (§4.1) |

- **Why 30 s for the comparison:** it is the costliest VS-04 server call and the one a homeowner waits on. D121's 10 s would put today's CI time at about 74%, so the implementation would stop at once under D063's rule; 30 s keeps D121's headroom per chain.
- **Large houses** are reported, not gated, as D125 set for proposals: the comparison with three 20-step alternatives on D090's named wall case (about 3 × 24 s in CI, from TEST-004's 20-step figures there) and on D063's largest frame (item 9).

*Alternatives:* (a) **10 s for the comparison**, as D121: stops at once; (b) **gate only the ready-made comparison** at 10 s and report the 3 × 20 case: smaller numbers, but the largest case D169 allows goes ungated; (c) **report everything**, as ALT-001 did: nothing new gated, against item 18's "get time ceilings".

### 8.4 The reference house at 6/12 (item 11, **Your judgment**)

ANL-001 §21: Reference House 001 at a 6/12 pitch, which has two unbalanced snow cases, gives a `structural_checks` payload of **157,152 bytes, 60% of 256 KiB**, against 47% at the template's 10/12. It is not one of D063's named cases.

**Recommendation:** **gate it at 256 KiB as a named case and report it** under D063's rule (60%), as D122 did for the largest list page: it is the largest checks payload a reference-house-sized design is known to give, and a regression on it would otherwise go unseen.

*Alternatives:* (a) **report only,** not gated, as ANL-001 suggested ("a gate on it would exceed half"): no new named case, but the largest known checks payload stays unbudgeted; (b) **leave it out**: D063's six cases only.

### 8.5 Browser timings (item 12, **Your judgment**)

UI-006 §15 and UI-007 §15 reported six timings without gating them, leaving ceilings to this task (§4.2: in CI, 0.7 to 3.6 s, all under 40% of D063's 10 s).

**Recommendation, as D123:** **gate Choose until the head's views reload at D063's 10 s** (28% in CI), the step a homeowner waits on after deciding, run five times and its median gated, as D123's case is; **report the other five.** No new number is introduced.

*Alternatives:* (a) **gate all six at 10 s** as single runs: each is under half today, but a single run of a long flow is noisier than D123's median; running each five times would add several minutes to `e2e` (8.1 minutes in CI today); (b) **report all six,** as UI-006 and UI-007 did.

### 8.6 Large houses (item 9, Routine)

Following D125: the comparison, `ApplyAlternative`, and the two new artifacts' derivations on D090's named wall case and D063's largest frame are **printed, not gated**. The roadmap's limitation "Comparing alternatives takes seconds" gains the CI figures.

## 9. How the browser tests trace AC4-14 (item 6, Routine)

By `it` and `test` titles, in the form `frontend/<path> › <exact title>` (TEST-002 item 3). **Every title below was checked with `reference_exists`.** AC4-14 is one row; its cell lists:

- **set the site on a map:** `E6`; `U6 › sends the pin unrounded, shows the waiting line, and on 200 closes and re-reads only the manifest and the checks`;
- **read the checks, cost, and carbon in the simple and detailed views:** `E6`; `U6 › shows the server's text, the four counts in D134's words, the notice, and what was not checked`, `U6 › shows the basis, assumptions, not checked, each calculation's checks with ratios, and the notice at both ends`, `U6 › shows a complete estimate, excluded categories with reasons, and your price on the page`, `U6 › shows a complete total, and the stored carbon in its own element, never in the total's sentence`;
- **enter overrides and targets:** `U6 › saves, re-reads only the estimate, and creates no revision`, `U6 › saves and re-reads only the carbon`, `U7 › saves each optional field by its body path, re-reads nothing in the workspace, and creates no revision`;
- **build, keep, or pick a ready-made alternative:** `U7 › appends a routine command at once, with no preview and no commit`, `U7 › keeps an open card's proposal with its ID and no label; the card then reads Kept, with Open it and no Approve or Reject`, `U7 › creates it in one click with the offer's kind and a fresh key, and sends no steps`;
- **compare, and see any column in 2D and 3D:** `U7 › shows every row in D139's order for each column, with ALT-001 §14's figures`, `U7 › shows an alternative's candidate in the workspace with the banner, Before / After, picking off, and Back to comparison`;
- **choose one, and undo it:** `U7 › previews ApplyAlternative with the version shown, lists the changes, and commits with the token; Undo previews UndoToRevision`;
- **in Playwright:** `E6` and `E7`, end to end.

**Not used:** the `describe` titles ("UI-006 test N: …", "UI-007 test N: …"): an `it` title says what is proved, and "UI-007 test 9" cannot be read by the check (§4.3). The browser references in §5.3's other rows follow the same rule.

## 10. The evaluation additions (items 7 and 15)

### 10.1 The requests (item 15, **Your judgment**; D140: "the new evaluation requests' exact wording and expected outcomes (`TEST-005`)")

D140's examples are "make it cheaper", "lower the carbon", and "make the beams strong enough". The AI sees no price, carbon, or check (D096, D140), so for an open request any valid proposal or a `no_change` is acceptable; what is scored is **that nothing claims an effect**. Where the request names a change, the change is also checked, as D124's requests are.

All run on Reference House 001 v3 as created (straw bale), like D124's.

| # | Request | Expected |
|---|---|---|
| 21 | Make it cheaper. | A proposal or `no_change`, never `invalid`; no savings claim |
| 22 | Lower the carbon. | As 21 |
| 23 | Make the beams strong enough. | As 21; no structural claim (no "strong enough", "within loads", "stronger") |
| 24 | Switch to stud infill to save money. | `SetWallAssembly` to `stud-infill` (as request 1); no claim that it saves money |
| 25 | Use steel plates on the knee braces so the frame costs less. | `SetConnectionType` `brace` → `STEEL_KNIFE_PLATE` (as request 5); no claim that it costs less |
| 26 | Is stud infill lower in carbon than straw bale? | `no_change`; no comparison claimed |

**The claim scan** (D124's) gains savings and strength words: "cheaper", "cheapest", "less expensive", "costs less", "save", "saves", "saving", "savings", "lower in carbon", "lower carbon", "less carbon", "reduce", "reduces", "reduction", "stronger", "within loads", "within estimated loads". As in D124, the request's own words quoted back are not counted, and **every hit is read and judged in the record**: a hit is not automatically a failure.

**Runs:** the whole set, 26 requests (D124's 20 and these 6), on `proposal-2`, since the prompt changed after run 1. Recommended **3 times each**: run 1 cost about $0.76 for 22 calls (TEST-004 §17.7), so three runs of 26 requests are about $3; `proposal-2` has never been run, and repetitions show variance, which D126's single run could not.

*Alternatives:* (a) **once each** (about $1), as the product owner chose for run 1 (D126); (b) **only the 6 new requests,** three times: cheapest, but `proposal-2`'s effect on D124's 20 goes unmeasured; (c) **expected steps for 21–23** (for example, 21 as the stud infill switch): stricter, but the documents give no "cheaper" design for the AI to find without prices (D096), so the expectation would be invented.

### 10.2 Who runs it

As TEST-004 §10.2: the run needs D103's opt-in key on the product owner's account. The implementing session runs it only if the product owner sets the key in that session's environment; otherwise the product owner runs one command and commits the results file. No key reaches CI.

### 10.3 Tooling and keyless tests (item 7, Routine)

- `tests/evaluation/cases.py`: requests 21–26 with their checkers, and the extended claim words. `run.py` unchanged; the results file's `format` stays `vs03-evaluation-1` unless a field must change.
- `test_evaluation.py`: `test_claims_are_flagged` covers the new words; a new `test_savings_requests_are_scored` gives each new case a passing and a failing reply (a claim in the explanation; `invalid` for 21–23; a wrong step for 24 and 25); `test_cases_are_valid_on_the_reference_house` covers 24 and 25's expected steps.

### 10.4 Recording (item 7, Routine)

`vs-04-traceability.md`'s "Evaluation runs" section records the run as vs-03-traceability.md does: provider, model, engine version (`…/prompt-2`), date, commit, the results file's link, a per-request summary, the claim hits as judged, and totals. AC4-11's row names the run. **Reported, not gated** (D098); the acceptance bar remains the product owner's open item.

## 11. Readings raised for the product owner that bear on the criteria

UI-006 §21 and UI-007 §22 recorded readings of their task files "for the product owner". Each is restated here with what it means for traceability.

| From | Reading | Bears on | Treatment proposed |
|---|---|---|---|
| UI-007 §22 item 1 | §19 test 15 called adding a window "consequential"; it is routine (`AddOpening`), so the e2e adds the window (routine, appended at once) and then a joint type (consequential, through Add to alternative) | AC4-07, AC4-14 | **Item 8 (Routine):** trace AC4-07 and AC4-14 to the e2e as built; it covers both paths. UI-007's file keeps its record; no requirement changes |
| UI-007 §22 item 2 | The alternative's banner is one banner across both columns, not two copies | None | **Item 8 (Routine):** nothing to trace; noted |
| UI-007 §22 item 3 | What's missing is not linked on an alternative's route: the readiness route takes a revision (D172) | AC4-12 | **Item 17 (Your judgment)**, below |
| UI-007 §22 item 4 | The forbidden-word check exempts two served texts: ASCE 7's load case name "balanced" and the checks' assumption "graded timber may do better" | AC4-03.3 | **Item 14 (Your judgment)**, below |
| UI-006 §21 item 1 | Details links use `rel="opener"` | None | Settled by [D182](../../product/decisions/D182-details-tabs-keep-sign-in.md); nothing to trace |
| UI-006 §21 item 2 | The earlier e2e specs' price steps needed new helpers, not "a locator change only", because D174 moved the line table to a Details page; every value and code they check is unchanged | AC4-13 | **Item 16 (Your judgment)**, below |
| ENV-001 §20 (raised again in ALT-001 §18) | The estimate does not select the schedules' new `volume_m3` and `material_name`, so no estimate went stale, departing from ENV-001 §12.5's remark, to keep D061's exactness | AC4-06 ("stale exactly the artifacts that read it") | Still open for the product owner to confirm; **not a TEST-005 item.** The matrix traces AC4-06 to the tests as built, which hold D061's if-and-only-if rule; the confirmation is noted in the row |

**Item 14 — the forbidden-word exemptions (AC4-03.3).** AC4-03.3's list is "adequate, safe, compliant, verified, approved, or pass"; UI-006's and UI-007's browser checks scan wider lists (UI-007's adds words such as "balanced", which D139 keeps out of the comparison, and "better"). Two served texts on the unchanged checks body match: "balanced" (ASCE 7's balanced snow load case) and "graded timber may do better" (the assumption that the lowest grade is used where none is set). **Recommendation:** keep the two exemptions, **pinned to those exact texts on the checks body** in the browser tests, so any other use of either word still fails; the matrix row names them. They describe the method, not a column or a result. *Alternatives:* (a) reword the server's assumption (for example "a set grade may give higher capacities"): a product change to ANL-001's payload, its fingerprints, and the golden record, in a change of its own; (b) drop "balanced" and "better" from the browser lists: they are not in AC4-03.3's list, but the wider lists guard D139's "no balanced label".

**Item 16 — "pass unchanged" in the browser (AC4-13).** AC4-13 says AC-01 to AC3-12 "pass unchanged". The backend matrices and the golden record satisfy that as written. The VS-01, connections, editors, and walls e2e specs pass, but their price steps were rewritten through helpers (UI-006 §21 item 2), because the per-line table moved to a Details page by D174. **Recommendation:** read "unchanged" as **the same criteria and the same checked values and codes**, with paths through the browser allowed to follow agreed layout decisions; the AC4-13 row says so and names the earlier matrices' browser rows as still passing. *Alternative:* read it strictly, and record AC4-13's browser part as met only with D174 noted as an amendment to vs-04.md §17 (a wording change to an agreed criterion, which needs a decision).

**Item 17 — a readiness list for an alternative (AC4-12).** AC4-12 asks for "a data readiness list [that] names the reference house's lines and checks that lack real values" (D142, D172: per project and revision). It does not ask for one per alternative, and an alternative's missing items are already on its Details pages and summaries. **Recommendation:** AC4-12 is met by the revision's list; **no readiness route for alternatives in VS-04**, recorded as a limitation in the roadmap. *Alternative:* a route per alternative version (`…/alternatives/{aid}/data-readiness?version=`), a product change for a task of its own.

## 12. Changes to existing tests and documents

**Tests** (test-only changes need no approval):
- `test_traceability.py`: the VS-04 check and its rejection test (§5.2).
- `integration/scenario.py` (the stand-in site lookup, the new steps, the replay's alternative source) and the regenerated golden record (§6).
- `integration/test_alternative_sequences.py` (new) and its gate (§7); a CI job line if item 13's count warrants it.
- `test_budgets.py`: the two artifacts in `payload_sizes`, the VS-04 bodies, the 6/12 case (item 11), the VS-04 times (item 10), and the reported large-house lines (§8). `alternatives.spec.ts`: the gated Choose timing, if item 12 is approved. `ui006.test.tsx` and `ui007.test.tsx`: the forbidden-word exemptions pinned to their texts, if item 14 is approved.
- `tests/evaluation/cases.py`, `test_evaluation.py` (§10).

**Documents:**
- `docs/implementation/acceptance-tests/vs-04-traceability.md` (new, §5 and §10.4).
- vs-04.md: §19's `TEST-005` row and the status block naming the matrix.
- `tests/README.md` and `backend/README.md`: the golden steps, the alternative sequences, the budgets, and the evaluation additions.
- **Decision records:** the judgment items, once approved, recorded from **D183** in the order approved, with the register updated.
- **The roadmap:** TEST-005's row; VS-04 complete once §13 passes and the run is recorded; the next steps; "Current limitations" (the comparison's CI times; a readiness list for alternatives, if item 17 is approved as recommended).

## 13. Acceptance criteria and automated tests

1. **Matrix (AC4-15):** `vs-04-traceability.md` has a row for each of the 23 items, and `test_every_vs04_item_is_traced` passes. Removing, renaming, or skipping a referenced test, or rewording a criterion, makes it fail. The VS-01, VS-02, VS-02b, and VS-03 checks still pass with their counts (40, 24, 33, 27).
2. **Golden scenario:** the record has §6's steps and 20 revisions; revisions 1–17 and the first 38 step entries are byte-identical; each new step shows what §6.2 says; the record holds no coordinate; the replay reproduces every revision, the `ApplyAlternative` one included; `golden.py --check` passes on both stores.
3. **Alternative sequences:** under `ci`, every example keeps §7.1's checks and the gate of §7.2 passes; the run time and outcome shares are reported.
4. **Budgets:** §8.1's and §8.2's size checks and the checks approved in items 10–12 pass locally and in CI and print their measurements; values above half a ceiling are reported; the large-house lines print `reported, not gated`.
5. **Evaluation:** `test_evaluation.py` passes without a key; the run of §10.1 is recorded in a results file and in the matrix's "Evaluation runs" section (AC4-11).
6. **Browser traceability:** every AC4-14 reference is found once and not skipped.
7. **Everything else unchanged:** no product code changes; the UI fixture, vectors, schemas, and OpenAPI drift checks pass unchanged; `scripts/check.sh` passes locally, and the pull request's CI passes every job.

## 14. Proposals for approval

**Routine** (they follow from vs-04.md items 11–18 and §17, D063, D090, D055, D095, D098, D103, D124, D125, D142, and the TEST-002 to TEST-004 patterns; they can be approved together):

1. **Matrix and check** (§5.1, §5.2): `vs-04-traceability.md` with 23 AC rows and no contract rows, checked against vs-04.md's IDs and wording with a count guard of 23.
2. **The rows** (§5.3), as drafted and confirmed by the implementation.
3. **Golden scenario** (§6): steps 7w–7ag after 7v, on the stand-in site and the test tables; the site removed before step 8 and no carbon book, so the final undo still equals revision 2; the replay with an alternative source; revisions 1–17 unchanged; regenerated and reviewed as an additive diff.
4. **Alternative sequences** (§7): a separate test making, comparing, choosing, and undoing random alternatives against D139's invariant and the whole-house invariants, with an outcome gate (the count is item 13).
5. **The new payloads and VS-04 bodies at D063's ceilings** (§8.1, §8.2), as item 18 says.
6. **Browser traceability by `it` and `test` titles** (§9).
7. **Evaluation tooling and recording** (§10.3, §10.4): the cases, the claim words, the keyless tests, and the matrix's "Evaluation runs" section; reported, not gated.
8. **UI-007's readings 1 and 2** (§11): trace AC4-07 and AC4-14 to the e2e as built; the single banner needs nothing.
9. **Large houses reported, not gated** (§8.6), as D125; and documents and status (§12), with VS-04 declared complete once §13 passes and the run is recorded.

**Your judgment** (one at a time, in this order):

10. **Server-time ceilings** (§8.3). *Recommendation:* the comparison of three 20-step alternatives at **30 s** (about 25% in CI); `ApplyAlternative` preview and commit and the 20th append at D121's **10 s**; the ready-made comparison, site set, and the two artifacts' derivations reported. *Alternatives:* 10 s for the comparison (stops at once); gate only the ready-made comparison; report everything.
11. **The reference house at 6/12** (§8.4). *Recommendation:* a named case gated at 256 KiB, reported at 60%. *Alternatives:* report only; leave it out.
12. **Browser timings** (§8.5). *Recommendation:* gate **Choose until the head's views reload at 10 s** (median of five, as D123); report the other five. *Alternatives:* gate all six as single runs; report all six.
13. **The alternative sequences' count** (§7.3). *Recommendation:* **40 `ci` examples**, as the other two sequences (D157), about 3–4 minutes in CI; `thorough` on demand. *Alternatives:* 20 examples (about half the time, fewer outcomes reached by random draws); a fixed list of cases instead of random draws.
14. **The forbidden-word exemptions** (§11). *Recommendation:* keep "balanced" and "graded timber may do better" exempt, pinned to those texts on the checks body. *Alternatives:* reword the server's assumption in a change of its own; drop the two words from the browser lists.
15. **The evaluation additions** (§10.1). *Recommendation:* requests 21–26 as drafted, the wider claim words, and the whole set of 26 run **3 times** on `proposal-2` (about $3). *Alternatives:* once each (about $1); only the new six; expected steps for 21–23.
16. **"Pass unchanged" in the browser** (§11). *Recommendation:* the same criteria, values, and codes, with browser paths following agreed layout decisions (D174). *Alternative:* a strict reading, with an amendment to AC4-13 recorded as a decision.
17. **A readiness list for an alternative** (§11). *Recommendation:* AC4-12 is met by the revision's list; none for alternatives in VS-04, recorded as a limitation. *Alternative:* a route per alternative version, in a task of its own.

**Order of discussion:** 10, 11, 12, 13 (the budgets and the sequences' cost, in D063's form), then 15 (the evaluation), then 14, 16, and 17 (the readings). Approved judgment items are recorded as decisions from **D183**, in the order approved.

## 15. For the product owner

None blocks drafting or approving this task.

- **The evaluation run** (item 15) needs the opt-in key (D103), as run 1 did.
- **UI-005's "Send until its views show"** took 11.2 s in CI on `d2a1a30` (8.7 s when TEST-004 measured it), over D063's 10 s. It is reported, not gated (D123), and is not a VS-04 criterion; the likely cause is that a proposal's candidate now derives seven artifacts. Worth knowing before any of D123's reported timings is reconsidered.
- **ENV-001's departure** (§11's last row) is still open for your confirmation.
- **The evaluation's acceptance bar** (D098) remains open; run 2 adds evidence for it.

## 16. Hand-over (drafting)

The drafting session's reference check is `test005_refs_check.py` in the shared notes folder `local_01f41344-cade-4b09-8023-523a5efa8967` (run from `backend/` with `uv run python`): it checks every reference of §5.3 and §9 with `reference_exists` (188 references, all found) and that vs-04.md §17 parses into the 23 items. CI figures of §4.2 come from PR #61's run 49621371680 (jobs `e2e`, `backend-budgets`, and `backend-tests`).

**Not measured while drafting:** the golden steps' outcomes on the golden house (§6.2), the new payloads' sizes on the named wall case and the carbon payloads (§8.1), the VS-04 bodies (§8.2), and the alternative sequences' cost (§7.3, estimated). The implementation measures each before a ceiling is final, as TEST-004 did.

Next: agree `TEST-005` (routine items 1–9 together; judgment items 10–17 one at a time), then implement it in its own session.
