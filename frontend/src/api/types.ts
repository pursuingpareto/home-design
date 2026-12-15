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
export type MaterialFactor = S["MaterialFactor"];
export type ConnectionFactor = S["ConnectionFactor"];
export type FactorRange = S["FactorRange"];
export type StoredCarbonBook = S["StoredCarbonBook"];
export type CarbonBookSet = S["CarbonBookSet"];
// SITE-001: the private site and the lookup's status (UI-006 §13).
export type Site = S["Site"];
export type SiteSnow = S["SiteSnow"];
export type SiteElevation = S["SiteElevation"];
export type SetSiteResponse = S["SetSiteResponse"];
export type SiteLookupStatus = S["SiteLookupStatus"];
export type ChecksPayload = StructuralChecksPayload;
export type CarbonPayload = EmbodiedCarbonPayload;
export type MoneyRange = S["MoneyRange"];
export type AllowanceEntry = S["AllowanceEntry"];
export type AllowanceExcluded = S["AllowanceExcluded"];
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

// ALT-001: alternatives, the comparison, targets, and the data readiness list (UI-007 §14).
export type Alternative = S["AlternativeRecord"];
export type AlternativeSummary = S["AlternativeSummary"];
export type AlternativeList = S["AlternativeList"];
export type AlternativeOrigin = S["AlternativeOrigin"];
export type AlternativeStatus = AlternativeSummary["status"];
export type AlternativeStep = Alternative["steps"][number];
export type AlternativeStepPreview = S["AlternativeStepPreview"];
export type CreateAlternativeRequest = S["CreateAlternativeRequest"];
export type ReadyMadeOffer = S["ReadyMadeOffer"];
export type ReadyMadeOffers = S["ReadyMadeOffers"];
export type ReadyMadeKind = ReadyMadeOffer["kind"];
export type ApplyAlternative = S["ApplyAlternative"];
export type Comparison = S["Comparison"];
export type ComparisonColumn = S["ComparisonColumn"];
export type Lowest = S["Lowest"];
export type ColumnTargets = S["ColumnTargets"];
export type TargetStanding = S["TargetStanding"];
export type Targets = S["SetTargetsRequest"];
export type StoredTargets = S["StoredTargets"];
export type TargetsSet = S["TargetsSet"];
export type DataReadiness = S["DataReadiness"];
export type ReadinessItem = S["ReadinessItem"];

/** An envelope whose payload is typed by its artifact type (artifacts.md §5–8). */
export type TypedEnvelope<P> = Omit<Envelope, "payload"> & { payload?: P | null };
export type PlanEnvelope = TypedEnvelope<Plan2dPayload>;
export type MeshEnvelope = TypedEnvelope<Mesh3dPayload>;
export type ScheduleEnvelope = TypedEnvelope<TimberSchedulePayload>;
export type AssemblyScheduleEnvelope = TypedEnvelope<AssemblySchedulePayload>;
export type EstimateEnvelope = TypedEnvelope<EstimatePayload>;
export type ChecksEnvelope = TypedEnvelope<StructuralChecksPayload>;
export type CarbonEnvelope = TypedEnvelope<EmbodiedCarbonPayload>;
/** The candidate's views (UI-005 §8), with their payloads typed as the stored views' are. */
export type ProposalViews = Omit<S["ProposalViews"], "plan2d" | "mesh3d"> & { plan2d: PlanEnvelope; mesh3d: MeshEnvelope };
/** An alternative's candidate views (UI-007 §6, §7.7), typed likewise. */
export type AlternativeViews = Omit<S["AlternativeViews"], "plan2d" | "mesh3d"> & { plan2d: PlanEnvelope; mesh3d: MeshEnvelope };

export interface PayloadByType {
  plan2d: Plan2dPayload;
  mesh3d: Mesh3dPayload;
  timber_schedule: TimberSchedulePayload;
  assembly_schedule: AssemblySchedulePayload;
  preliminary_estimate: EstimatePayload;
  structural_checks: StructuralChecksPayload;
  embodied_carbon: EmbodiedCarbonPayload;
}

/**
 * The artifacts the revision bar's chips and the impact dialog name. The structural checks and embodied carbon
 * (UI-006) have their own panels with their own states, so these lists are unchanged (AC4-13).
 */
export const ARTIFACT_TYPES: readonly ArtifactType[] = ["plan2d", "mesh3d", "timber_schedule", "assembly_schedule", "preliminary_estimate"];
