/** Names for the generated OpenAPI types (D028). Nothing here is written by hand except the narrowing. */

import type { components } from "./schema";

type S = components["schemas"];

export type ArtifactType = S["ArtifactEnvelope"]["artifact_type"];
export type ArtifactStatus = S["ArtifactEnvelope"]["status"];
export type Envelope = S["ArtifactEnvelope"];
export type Manifest = S["Manifest"];
export type Plan2dPayload = S["Plan2dPayload"];
export type Mesh3dPayload = S["Mesh3dPayload"];
export type TimberSchedulePayload = S["TimberSchedulePayload"];
export type AssemblySchedulePayload = S["AssemblySchedulePayload"];
export type EstimatePayload = S["PreliminaryEstimatePayload"];
export type StructuralChecksPayload = S["StructuralChecksPayload"];
export type EmbodiedCarbonPayload = S["EmbodiedCarbonPayload"];
export type ProjectSummary = S["ProjectSummary"];
export type ProjectResponse = S["ProjectResponse"];
export type RevisionSummary = S["RevisionSummary"];
export type CommitResponse = S["CommitResponse"];
export type PreviewResponse = S["PreviewResponse"];
export type Snapshot = S["Snapshot"];
export type PriceBook = S["PriceBook"];
export type PriceRow = S["OverrideRow"];
export type LegacyPriceBook = S["LegacyPriceBook"];
export type StoredPriceBook = S["StoredPriceBook"];
export type PriceBookSet = S["PriceBookSet"];
// ENV-001: the owner's carbon factors (D167); the editor is UI-006's.
export type CarbonBook = S["CarbonBook"];
export type StoredCarbonBook = S["StoredCarbonBook"];
export type CarbonBookSet = S["CarbonBookSet"];
export type ErrorBody = S["ErrorBody"];
export type ErrorDetail = S["ErrorDetail"];
export type Command = S["CommitRequest"]["command"];
export type SetFootprintDimensions = S["SetFootprintDimensions"];
export type UndoToRevision = S["UndoToRevision"];
export type ScheduleRow = S["ScheduleRow"];
export type MeshMember = S["MeshMember"];
// VS-03 proposals (UI-005 §11; ai-proposals.md §9).
export type AiStatus = S["AiStatus"];
export type ProposalRecord = S["ProposalRecord"];
export type ProposalSummary = S["ProposalSummary"];
export type ProposalList = S["ProposalList"];
export type ProposalStep = ProposalRecord["steps"][number];
export type PreviewStep = S["PreviewStep"];
export type ApplyProposal = S["ApplyProposal"];
export type CreateProposalRequest = S["CreateProposalRequest"];

/** An envelope whose payload is typed by its artifact type (artifacts.md §5–8). */
export type TypedEnvelope<P> = Omit<Envelope, "payload"> & { payload?: P | null };
export type PlanEnvelope = TypedEnvelope<Plan2dPayload>;
export type MeshEnvelope = TypedEnvelope<Mesh3dPayload>;
export type ScheduleEnvelope = TypedEnvelope<TimberSchedulePayload>;
export type AssemblyScheduleEnvelope = TypedEnvelope<AssemblySchedulePayload>;
export type EstimateEnvelope = TypedEnvelope<EstimatePayload>;
/** The candidate's views (UI-005 §8), with their payloads typed as the stored views' are. */
export type ProposalViews = Omit<S["ProposalViews"], "plan2d" | "mesh3d"> & { plan2d: PlanEnvelope; mesh3d: MeshEnvelope };

export interface PayloadByType {
  plan2d: Plan2dPayload;
  mesh3d: Mesh3dPayload;
  timber_schedule: TimberSchedulePayload;
  assembly_schedule: AssemblySchedulePayload;
  preliminary_estimate: EstimatePayload;
  structural_checks: StructuralChecksPayload;
  embodied_carbon: EmbodiedCarbonPayload;
}

/** The artifacts the workspace shows today. `structural_checks` (ANL-001) and `embodied_carbon` (ENV-001) get their panels in UI-006. */
export const ARTIFACT_TYPES: readonly ArtifactType[] = ["plan2d", "mesh3d", "timber_schedule", "assembly_schedule", "preliminary_estimate"];
