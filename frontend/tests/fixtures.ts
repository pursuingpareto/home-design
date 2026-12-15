/** Typed access to the captured Reference House 001 fixtures (backend: homedesign.api.ui_fixtures). */

import raw from "./fixtures/reference-house-001.json";

import type {
  AssemblyScheduleEnvelope,
  AssemblySchedulePayload,
  EstimateEnvelope,
  Manifest,
  MeshEnvelope,
  PlanEnvelope,
  PreviewResponse,
  ProjectResponse,
  AiStatus,
  CarbonEnvelope,
  ChecksEnvelope,
  ErrorBody,
  SetSiteResponse,
  SiteLookupStatus,
  StoredCarbonBook,
  ProposalList,
  ProposalRecord,
  ProposalViews,
  RevisionSummary,
  ScheduleEnvelope,
  SetFootprintDimensions,
  Command,
  Snapshot,
  StoredPriceBook,
  Alternative,
  AlternativeList,
  AlternativeStepPreview,
  AlternativeViews,
  CommitResponse,
  Comparison,
  DataReadiness,
  ReadyMadeOffers,
  StoredTargets,
  TargetsSet,
} from "../src/api/types";

interface Envelopes {
  plan2d: PlanEnvelope;
  mesh3d: MeshEnvelope;
  timber_schedule: ScheduleEnvelope;
  assembly_schedule: AssemblyScheduleEnvelope;
  preliminary_estimate: EstimateEnvelope;
  structural_checks: ChecksEnvelope;
  embodied_carbon: CarbonEnvelope;
}

/** A captured error reply (UI-006 §16). */
interface Captured {
  status: number;
  retry_after?: string;
  body: { error: ErrorBody };
}

export const fixture = raw as unknown as {
  project: ProjectResponse;
  revisions: RevisionSummary[];
  snapshot: Snapshot;
  manifest: Manifest;
  envelopes: Envelopes;
  estimate_complete: EstimateEnvelope;
  /** EST-002 §15.3: an empty price table and no book. */
  estimate_unavailable: EstimateEnvelope;
  price_book: StoredPriceBook;
  width_command: SetFootprintDimensions;
  width_preview: PreviewResponse;
  /** UI-003 §11: eave braces off, and `joist-beam` → `JOIST_HANGER`, from the created house. */
  frame_command: Command;
  frame_preview: PreviewResponse;
  type_command: Command;
  type_preview: PreviewResponse;
  /** UI-004 §14: `SetWallAssembly` to stud infill, its committed envelopes, and re-identifying `y1`. */
  assembly_command: Command;
  assembly_preview: PreviewResponse;
  stud_infill_envelopes: Envelopes;
  reidentify_command: Command;
  reidentify_preview: PreviewResponse;
  /** TEST ONLY: the created house's assembly schedule with test-only declared values (backend builder). */
  assembly_schedule_declared: { _note: string; payload: AssemblySchedulePayload };
  /** UI-005 §14: the AI's status in its three shapes. */
  ai_status_scripted: AiStatus;
  ai_status_anthropic: AiStatus;
  ai_status_off: AiStatus;
  /** One record per scripted outcome of UI-005 §12, from the scripted engine on the fixture project (fixed keys). */
  proposals: Record<ProposalName, ProposalRecord>;
  proposal_list: ProposalList;
  apply_preview_stud_40ft: PreviewResponse;
  apply_preview_remove_windows: PreviewResponse;
  apply_preview_posts: PreviewResponse;
  apply_preview_move_window: PreviewResponse;
  proposal_views_stud_40ft: ProposalViews;
  /** The history of a project like the fixture's after approving the stud infill proposal. */
  revisions_with_proposal: RevisionSummary[];
  /** UI-006 §16: the site lookup's status with the stand-ins and with nothing configured. */
  site_lookup_standin: SiteLookupStatus;
  site_lookup_none: SiteLookupStatus;
  /** Set-site replies: D142's test site (stand-in 50 psf), a case study, Alaska, a service failure, and not configured. */
  site_found: SetSiteResponse;
  site_case_study: SetSiteResponse;
  site_alaska: SetSiteResponse;
  site_service_failed: SetSiteResponse;
  site_not_configured: SetSiteResponse;
  /** The checks with the test analysis tables: no site, the test site, and Alaska. */
  checks_no_site: ChecksEnvelope;
  checks_test_site: ChecksEnvelope;
  checks_alaska: ChecksEnvelope;
  /** The estimate with the test tables (the project the checks were captured on), and with `price_book_full`. */
  estimate_checked: EstimateEnvelope;
  estimate_full_book: EstimateEnvelope;
  price_book_full: StoredPriceBook;
  carbon_complete: CarbonEnvelope;
  carbon_partial: CarbonEnvelope;
  carbon_unavailable: CarbonEnvelope;
  carbon_with_book: CarbonEnvelope;
  carbon_book: StoredCarbonBook;
  site_422: Captured;
  site_429: Captured;
  price_book_422: Captured;
  carbon_book_422: Captured;
  /** UI-007 §17: alternatives, the comparison, targets, and data readiness, through the application. */
  ui007: Ui007;
};

/** UI-007 §17's captures (backend `build_alternatives`), on D142's test data unless named otherwise. */
export interface Ui007 {
  alternative_list_empty: AlternativeList;
  alternative_list: AlternativeList;
  ready_made_offers: ReadyMadeOffers;
  readiness_test: DataReadiness;
  readiness_real: DataReadiness;
  targets_none: { targets: StoredTargets | null };
  targets_set: TargetsSet;
  targets: { targets: StoredTargets | null };
  comparison_current: Comparison;
  comparison_ab: Comparison;
  comparison_b: Comparison;
  comparison_missing: Comparison;
  alternative_a: Alternative;
  alternative_b: Alternative;
  alternative_kept: Alternative;
  alternative_kept_discarded: Alternative;
  alternative_user: Alternative;
  alternative_user_appended: Alternative;
  alternative_user_removed: Alternative;
  alternative_b_chosen: Alternative;
  alternative_a_out_of_date: Alternative;
  alternative_a_recreated: Alternative;
  alternative_x_out_of_date: Alternative;
  alternative_a_snapshot: Snapshot;
  alternative_a_views: AlternativeViews;
  alternative_a_artifacts: Omit<Envelopes, "plan2d" | "mesh3d">;
  alternative_step_preview: AlternativeStepPreview;
  apply_preview_a: PreviewResponse;
  apply_preview_b: PreviewResponse;
  apply_preview_kept: PreviewResponse;
  commit_choose_b: CommitResponse;
  revisions_after_choose_b: RevisionSummary[];
  revisions_after_undo: RevisionSummary[];
  proposal_open: ProposalRecord;
  proposal_kept: ProposalRecord;
  error_alternative_limit: Captured;
  error_step_noop: Captured;
  error_version_conflict: Captured;
  error_not_open: Captured;
  error_proposal_not_open: Captured;
  error_ready_made_not_offered: Captured;
  error_recreate_refused: Captured;
  error_step_rejected: Captured;
  error_targets: Captured;
}

export type ProposalName =
  | "open_move_window"
  | "open_stud_40ft"
  | "open_remove_windows"
  | "open_posts"
  | "invalid_90ft"
  | "repaired_90ft"
  | "partial_bathroom"
  | "no_change_bathroom"
  | "rejected_move_window"
  | "out_of_date_remove_windows"
  | "applied_stud_40ft";

export const plan = fixture.envelopes.plan2d;
export const mesh = fixture.envelopes.mesh3d;
export const schedule = fixture.envelopes.timber_schedule;
/** The created house with the test price table and no book: partial (EST-002 §15.1 case A). */
export const estimatePartial = fixture.envelopes.preliminary_estimate;
export const estimateNone = fixture.estimate_unavailable;
export const estimateComplete = fixture.estimate_complete;
export const catalog = schedule.payload!.connection_catalog;
export const assemblies = fixture.envelopes.assembly_schedule;
export const studInfill = fixture.stud_infill_envelopes;
export const proposals = fixture.proposals;
export const ui007 = fixture.ui007;
