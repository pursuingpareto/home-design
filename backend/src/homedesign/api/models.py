"""Request and response DTOs for the OpenAPI document (API-001 §8).

Handlers parse bodies strictly (body.py) and return the service dictionaries; these models describe
those shapes for clients. Contract tests validate real responses against the generated document.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel

from homedesign.dependencies.envelope import ArtifactEnvelope
from homedesign.estimating.carbonbook import CarbonBook
from homedesign.estimating.pricebook import LegacyPriceBook, PriceBook
from homedesign.model.commands.envelope import AnyCommand, CreateReferenceProject, ProposalStep

ArtifactStatus = Literal["CURRENT", "STALE", "MISSING", "UNAVAILABLE", "FAILED"]
ArtifactType = Literal["plan2d", "mesh3d", "timber_schedule", "assembly_schedule", "preliminary_estimate", "structural_checks", "embodied_carbon"]  # artifacts.md §1


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- requests ------------------------------------------------------------------------


class Command(RootModel[AnyCommand]):
    """Any command envelope, discriminated by `type` (interfaces.md §2)."""


class CreateProjectRequest(RootModel[CreateReferenceProject]):
    """The creation envelope (interfaces.md §2): `CreateReferenceProject` without project or base revision."""


class CommitRequest(_Strict):
    command: AnyCommand
    preview_token: str | None = Field(default=None, description="Required for consequential commands that are not no-ops (D047).")


class CreateProposalRequest(_Strict):
    """A request in words (API-002 §6.1; ai-proposals.md §8)."""

    request_key: str = Field(description="A canonical UUID chosen by the client: the idempotency key, per project and actor (D109).")
    request_text: str = Field(min_length=1, max_length=2000, description="At least one character that is not white space; at most 2,000 (D105).")
    follows_proposal_id: str | None = Field(default=None, description="The latest proposal of the thread this request follows (D110), or null.")


class RejectProposalRequest(_Strict):
    """An empty object (API-002 §7.3)."""


class SetSiteRequest(_Strict):
    """The project's private site (SITE-001 §6.1; D131): both keys required, JSON numbers, stored as sent."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{"latitude": 44.2622, "longitude": -72.5809}]})  # D142's test site

    latitude: float = Field(ge=-90, le=90, description="Degrees, WGS 84.")
    longitude: float = Field(ge=-180, le=180, description="Degrees, WGS 84.")


# --- responses ------------------------------------------------------------------------


class ErrorDetail(_Strict):
    path: str = Field(description="D036 path from the root of the validated document.")
    code: str = Field(description="Detail code from building-model.md §6.1.")
    value: Any = None
    related_paths: list[str] | None = Field(default=None, description="D037; omitted when empty.")


class ErrorBody(_Strict):
    code: str
    message: str = Field(description="Human-readable; not part of the contract.")
    details: list[ErrorDetail]
    request_id: str


class ErrorEnvelope(_Strict):
    error: ErrorBody


class ProjectResponse(_Strict):
    project_id: str
    head_revision_id: str
    head_sequence: int
    created_at: str
    permissions: list[Literal["read", "write"]]


class ProjectSummary(_Strict):
    project_id: str
    head_revision_id: str
    head_sequence: int
    created_at: str


class ProjectList(_Strict):
    projects: list[ProjectSummary] = Field(description="The caller's own projects, newest first (UI-001 §8.1).")


class CommitResponse(_Strict):
    project_id: str
    revision_id: str
    parent_revision_id: str | None
    operation_id: str
    sequence: int
    is_noop: bool
    artifact_statuses: dict[str, ArtifactStatus]
    replayed: Literal[True] | None = Field(default=None, description="Present (true) only for an idempotent retry.")


class FieldChange(_Strict):
    entity_kind: str
    entity_id: str
    field: str
    before: Any
    after: Any


class MemberRef(_Strict):
    id: str
    generation_key: str


class MemberChanges(_Strict):
    added: list[MemberRef]
    removed: list[MemberRef]
    updated: list[str]


class ConnectionRef(_Strict):
    id: str
    generation_key: str


class ConnectionChanges(_Strict):
    """Generated connections the commit adds, removes, or changes (CONN-001 §7.2), shaped like `members`."""

    added: list[ConnectionRef]
    removed: list[ConnectionRef]
    updated: list[str]


class WallRef(_Strict):
    id: str
    generation_key: str


class WallChanges(_Strict):
    """Generated walls the commit adds, removes, or changes (MODEL-006 §8.6), shaped like `members`."""

    added: list[WallRef]
    removed: list[WallRef]
    updated: list[str]


class WallFramingRef(_Strict):
    id: str
    generation_key: str


class WallFramingChanges(_Strict):
    """Generated wall framing pieces the commit adds, removes, or changes (MODEL-006 §8.6), shaped like `members`."""

    added: list[WallFramingRef]
    removed: list[WallFramingRef]
    updated: list[str]


class PreviewWarning(_Strict):
    code: str
    message: str


class PreviewStep(_Strict):
    """One step of an `ApplyProposal` or `ApplyAlternative` (MODEL-007 §6; ALT-001 §7): `args` as stored, so a step reference
    stays `{"created_by_step": j}`."""

    type: str
    args: dict[str, Any]
    classification: str
    is_noop: bool


class PreviewResponse(_Strict):
    preview_token: str
    expires_at: str
    base_revision_id: str
    revision_id: str | None
    command_hash: str
    classification: str
    classification_version: str
    confirmation_required: bool
    is_noop: bool
    changes: list[FieldChange]
    members: MemberChanges
    connections: ConnectionChanges
    walls: WallChanges
    wall_framing: WallFramingChanges
    impacted_artifacts: list[ArtifactType] = Field(
        json_schema_extra={"uniqueItems": True},
        description="Exactly the artifact types whose payload for the new revision differs from the base's, sorted; "
        "possibly empty (interfaces.md §3, DEP-001 §6). The others are reused unchanged.",
    )
    warnings: list[PreviewWarning]
    steps: list[PreviewStep] | None = Field(
        description="`ApplyProposal` and `ApplyAlternative` only: their steps in order, each with its own classification and `is_noop` "
        "(MODEL-007 §6; ALT-001 §7); null for every other command.",
    )


class RevisionSummary(_Strict):
    revision_id: str
    parent_revision_id: str | None
    sequence: int
    created_at: str
    operation_id: str | None
    command_type: str | None
    proposal_id: str | None = Field(description="The proposal the committing `ApplyProposal` applied, or null (API-002 §10.1).")
    alternative_id: str | None = Field(description="The alternative the committing `ApplyAlternative` chose, or null (ALT-001 §7; AC4-12).")


class RevisionList(_Strict):
    revisions: list[RevisionSummary]


class PriceBookSet(_Strict):
    price_book_id: str
    version: int
    set_at: str


class StoredPriceBook(_Strict):
    price_book_id: str
    version: int
    book: PriceBook | LegacyPriceBook  # a VS-01 version stays as stored, read as material prices (D162)
    set_by: str
    set_at: str


class PriceBookResponse(_Strict):
    price_book: StoredPriceBook | None


class CarbonBookSet(_Strict):
    carbon_book_id: str
    version: int
    set_at: str


class StoredCarbonBook(_Strict):
    carbon_book_id: str
    version: int
    book: CarbonBook
    set_by: str
    set_at: str


class CarbonBookResponse(_Strict):
    carbon_book: StoredCarbonBook | None


# --- proposals (API-002; ai-proposals.md §8–§12) -------------------------------------------------------

ProposalOutcomeName = Literal["proposal", "no_change", "invalid"]
ProposalStatus = Literal["open", "applied", "rejected", "superseded", "kept"]


class EngineIdentity(_Strict):
    engine: str = Field(description="`scripted` or the provider's name, `anthropic`.")
    version: str


class ProposalAttempt(_Strict):
    """A failed attempt's errors, as sent back to the engine for repair (ai-proposals.md §2.2)."""

    code: str
    details: list[ErrorDetail]


class ProposalRecord(_Strict):
    proposal_id: str
    project_id: str
    actor_id: str
    request_key: str
    base_revision_id: str = Field(description="The head the engine saw.")
    request_text: str
    thread_id: str
    follows_proposal_id: str | None
    thread_position: int = Field(ge=1, le=10)
    outcome: ProposalOutcomeName
    explanation: str
    steps: list[ProposalStep] = Field(description="As the engine wrote them, step references unresolved (D101); empty unless `proposal`.")
    unsupported: str | None
    no_change_reason: str | None
    attempts: list[ProposalAttempt]
    engine: EngineIdentity
    context_format: str
    status: ProposalStatus | None = Field(description="Derived on read (API-002 §5.1); null unless the outcome is `proposal`.")
    superseded_reason: Literal["follow_up", "head_moved"] | None
    superseded_by: str | None
    revision_id: str | None = Field(description="`applied` only: the revision the commit created.")
    alternative_id: str | None = Field(description="`kept` only: the alternative that holds the proposal's steps (ALT-001 §5.4).")
    closed_at: str | None
    warnings: list[PreviewWarning] = Field(description="`PRELIMINARY_UNVERIFIED` and `AI_GENERATED_UNVERIFIED`, on every record.")
    requested_at: str
    created_at: str
    replayed: Literal[True] | None = Field(default=None, description="Present (true) only for an idempotent retry (D109).")


class ProposalSummary(_Strict):
    proposal_id: str
    thread_id: str
    follows_proposal_id: str | None
    thread_position: int
    request_text: str
    outcome: ProposalOutcomeName
    status: ProposalStatus | None
    superseded_reason: Literal["follow_up", "head_moved"] | None
    superseded_by: str | None
    revision_id: str | None
    alternative_id: str | None
    step_count: int
    engine: EngineIdentity
    base_revision_id: str
    created_at: str
    closed_at: str | None


class ProposalList(_Strict):
    proposals: list[ProposalSummary] = Field(description="Newest first.")
    next_before: str | None = Field(description="Pass as `before` for the next page; null on the last page.")


class ProposalViews(_Strict):
    """The candidate's views (D094): the same IDs as the `ApplyProposal` preview and commit with this `command_id`."""

    proposal_id: str
    base_revision_id: str
    revision_id: str = Field(description="The revision the commit with this `command_id` would create.")
    plan2d: ArtifactEnvelope
    mesh3d: ArtifactEnvelope


class AiStatus(_Strict):
    """Whether the AI is available, and what the disclosure names (D096, D111)."""

    available: bool
    engine: str | None = Field(description="`scripted` or `anthropic`; null when the AI is off.")
    provider: str | None = Field(description="The provider the browser names (`Anthropic`); null for the scripted engine and when off.")
    model: str | None
    requests_per_hour: int | None


# --- the private site (SITE-001 §6; analysis.md §2) ------------------------------------------------------

SiteResultStatus = Literal["found", "unsupported", "not_available"]


class SiteReported(_Strict):
    value: str = Field(description="Exactly as the service gave it, as text.")
    unit: Literal["psf", "m"]


class SiteResultSource(_Strict):
    provider: str = Field(description="`asce-hazard-tool`, `usgs-epqs`, `standin`, or `none`.")
    version: str
    test_values: bool = Field(description="True for the stand-ins: test values, not real data (D142).")


class SiteSnow(_Strict):
    """ASCE 7-22's ground snow load for Risk Category II, or why there is none (SITE-001 §7.3; D144)."""

    status: SiteResultStatus
    reason: Literal["case_study", "alaska_local_values", "not_configured", "service_failed", "limit_at_service", "no_value", "unrecognized_reply"] | None
    standard: Literal["ASCE/SEI 7-22"]
    risk_category: Literal[2]
    ground_snow_load_kpa: float | None = Field(description="`found` only: the reported psf converted exactly, rounded once.")
    reported: SiteReported | None
    source: SiteResultSource
    retrieved_at: str


class SiteElevation(_Strict):
    """The site's elevation, or why there is none (SITE-001 §7.3). Shown and recorded, not used in loads."""

    status: Literal["found", "not_available"]
    reason: Literal["not_configured", "service_failed", "no_value", "unrecognized_reply"] | None
    elevation_m: float | None
    reported: SiteReported | None
    source: SiteResultSource
    retrieved_at: str


class Site(_Strict):
    """Owner-only; outside the design, its history, and the AI's context (D131, D146)."""

    latitude: float
    longitude: float
    set_at: str
    snow: SiteSnow
    elevation: SiteElevation


class SiteResponse(_Strict):
    site: Site | None


class SetSiteResponse(_Strict):
    site: Site
    looked_up: list[Literal["snow", "elevation"]] = Field(description="The results this request looked up rather than reused (D143); may be empty.")


class SiteSnowService(_Strict):
    available: bool
    provider: str | None = Field(description="`asce-hazard-tool` or `standin`; null when not configured.")
    provider_name: str | None = Field(description="The name the disclosure shows: `ASCE Hazard Tool` or `Test stand-in`.")
    standard: Literal["ASCE/SEI 7-22"]
    risk_category: Literal[2]
    test_values: bool


class SiteElevationService(_Strict):
    available: bool
    provider: str | None = Field(description="`usgs-epqs` or `standin`; null when not configured.")
    provider_name: str | None = Field(description="The name the disclosure shows: `USGS Elevation Point Query Service` or `Test stand-in`.")
    test_values: bool


class SiteLookupStatus(_Strict):
    """What the disclosure names and whether values are test values (SITE-001 §6.5, §11)."""

    snow: SiteSnowService
    elevation: SiteElevationService
    lookups_per_hour: int = Field(description="Lookups per actor per hour (D145).")


# --- alternatives, the comparison, targets, data readiness (ALT-001; alternatives.md) ---------------------------------

AlternativeStatus = Literal["open", "out_of_date", "chosen", "discarded"]
ReadyMadeKind = Literal["other_wall_assembly", "engineered_connections", "traditional_connections"]


class UserOrigin(_Strict):
    kind: Literal["user"]


class ReadyMadeOrigin(_Strict):
    kind: Literal["ready_made"]
    ready_made: ReadyMadeKind


class ProposalOrigin(_Strict):
    kind: Literal["proposal"]
    proposal_id: str = Field(description="An open proposal of this project (ai-proposals.md §8).")


class CreateAlternativeRequest(_Strict):
    """ALT-001 §5.1: an empty, ready-made, or kept alternative, on the current head."""

    request_key: str = Field(description="A canonical UUID chosen by the client: the idempotency key, per project and actor (as D109).")
    label: str | None = Field(default=None, min_length=1, max_length=80,
                              description="1 to 80 characters after trimming; required for `user` and `ready_made`; a kept proposal's "
                                          "defaults to its request text, cut to 80 characters.")
    origin: UserOrigin | ReadyMadeOrigin | ProposalOrigin = Field(discriminator="kind")


class AlternativeStepPreviewRequest(_Strict):
    """ALT-001 §5.2: one step, previewed on the candidate of `version`."""

    version: int = Field(ge=1)
    step: ProposalStep


class AppendAlternativeStepRequest(_Strict):
    request_key: str = Field(description="A canonical UUID: the idempotency key of this append, per alternative.")
    version: int = Field(ge=1, description="The latest version, as the editor read it (409 `ALTERNATIVE_VERSION_CONFLICT` otherwise).")
    step: ProposalStep


class RemoveLastStepRequest(_Strict):
    """D170: the latest version's steps without the last."""

    request_key: str
    version: int = Field(ge=1)


class DiscardAlternativeRequest(_Strict):
    """An empty object (ALT-001 §6.3)."""


class RecreateAlternativeRequest(_Strict):
    """D171: the out-of-date alternative's latest steps, run again on the head, stored all or nothing."""

    request_key: str
    label: str | None = Field(default=None, min_length=1, max_length=80)


class AlternativeOrigin(_Strict):
    kind: Literal["user", "proposal", "ready_made", "recreated"]
    proposal_id: str | None = None
    ready_made: ReadyMadeKind | None = None
    recreated_from: str | None = None
    recreated_from_version: int | None = None


class AlternativeSummary(_Strict):
    alternative_id: str
    project_id: str
    actor_id: str
    request_key: str
    label: str
    base_revision_id: str
    origin: AlternativeOrigin
    latest_version: int
    step_count: int
    status: AlternativeStatus = Field(description="Derived on read (ALT-001 §4).")
    revision_id: str | None = Field(description="`chosen` only: the revision choosing it created.")
    closed_at: str | None
    warnings: list[PreviewWarning] = Field(description="`PRELIMINARY_UNVERIFIED`, and `AI_GENERATED_UNVERIFIED` for origin `proposal`.")
    created_at: str


class AlternativeRecord(AlternativeSummary):
    version: int = Field(description="The version these steps are (the latest unless `version` was asked for).")
    steps: list[ProposalStep] = Field(description="As stored, step references unresolved (D101).")
    change: Literal["created", "appended", "removed_last"]
    version_created_at: str
    replayed: Literal[True] | None = Field(default=None, description="Present (true) only for an idempotent retry.")


class AlternativeList(_Strict):
    alternatives: list[AlternativeSummary] = Field(description="Newest first, every status.")
    next_before: str | None


class ReadyMadeOffer(_Strict):
    kind: ReadyMadeKind
    label: str
    steps: list[ProposalStep]


class ReadyMadeOffers(_Strict):
    base_revision_id: str
    offers: list[ReadyMadeOffer] = Field(description="Only the switches that change the current design (ALT-001 §5.5).")


class AlternativeStepPreview(_Strict):
    """The preview body of one step on the alternative's candidate (interfaces.md §3), without a token: nothing it previews changes the head."""

    base_revision_id: str
    revision_id: str | None
    command_hash: str
    classification: str
    classification_version: str
    confirmation_required: bool
    is_noop: bool
    changes: list[FieldChange]
    members: MemberChanges
    connections: ConnectionChanges
    walls: WallChanges
    wall_framing: WallFramingChanges
    impacted_artifacts: list[ArtifactType]
    warnings: list[PreviewWarning]
    steps: list[PreviewStep] | None


class AlternativeViews(_Strict):
    """The candidate's views (D094, D117), not stored."""

    alternative_id: str
    version: int
    base_revision_id: str
    revision_id: str = Field(description="The candidate's revision ID: not a stored revision.")
    plan2d: ArtifactEnvelope
    mesh3d: ArtifactEnvelope


class ComparisonArtifact(_Strict):
    generator_id: str | None
    generator_version: str | None
    input_fingerprint: str | None
    status: ArtifactStatus


class CostTotals(_Strict):
    low_minor: int
    high_minor: int
    currency: Literal["USD"]


class CostRow(_Strict):
    status: Literal["complete", "partial", "none", "not_available"]
    totals: CostTotals | None = Field(description="Only when complete (D161): never a partial sum.")
    missing: list[str]


class CarbonTotals(_Strict):
    low_kg: int
    high_kg: int


class StoredCarbon(_Strict):
    coverage: Literal["complete", "partial", "none"]
    total: CarbonTotals | None


class CarbonRow(_Strict):
    status: Literal["complete", "partial", "none", "not_available"]
    totals: CarbonTotals | None = Field(description="Fossil A1–A3, only when complete.")
    stored: StoredCarbon | None = Field(description="Beside the total, never subtracted (D137).")
    missing: list[str]


class StructureRow(_Strict):
    status: Literal["available", "not_available"]
    checked: int | None
    within_estimated_loads: int | None
    over_capacity: int | None
    not_checked: int | None
    missing_information: int | None
    connections_not_checked: int | None
    text: str | None
    over_capacity_flag: bool


class HeatLossRow(_Strict):
    status: Literal["known", "missing_information", "not_available"]
    u_value_w_m2_k: float | None
    missing_values: int | None = Field(description="How many layer values are missing (D071, D072).")


class ConnectionCount(_Strict):
    connection_type: str
    count: int


class QuantitiesRow(_Strict):
    frame_timber_volume_m3: float | None
    net_wall_area_m2: float | None
    connections_by_type: list[ConnectionCount] | None


class ChangeCounts(_Strict):
    added: int
    removed: int
    updated: int


class ChangesRow(_Strict):
    is_noop: bool
    step_count: int
    changes: int = Field(description="Field changes of authored records, as the confirmation dialog lists them.")
    members: ChangeCounts
    connections: ChangeCounts
    walls: ChangeCounts
    wall_framing: ChangeCounts


class TargetStanding(_Strict):
    status: Literal["within", "over", "straddles", "missing"]
    text: Literal["Within target", "Over target", "Range straddles target", "Missing information"]


class ColumnTargets(_Strict):
    budget: TargetStanding | None = None
    carbon: TargetStanding | None = None
    wall_heat_loss: TargetStanding | None = None


class ColumnSource(_Strict):
    kind: Literal["current", "alternative"]
    revision_id: str | None = None
    alternative_id: str | None = None
    version: int | None = None
    label: str | None = None
    origin: Literal["user", "proposal", "ready_made", "recreated"] | None = None
    base_revision_id: str | None = None


class ComparisonColumn(_Strict):
    column: int
    source: ColumnSource
    artifacts: dict[str, ComparisonArtifact]
    cost: CostRow
    carbon: CarbonRow
    structure: StructureRow
    heat_loss: HeatLossRow
    quantities: QuantitiesRow
    changes: ChangesRow | None = Field(description="Null for the current design.")
    targets: ColumnTargets = Field(description="Absent keys: targets that are not set.")


class Lowest(_Strict):
    result: Literal["lowest", "missing_information", "ranges_overlap"]
    column: int | None
    over_capacity: bool | None = Field(description="With `lowest`: the column's over-capacity flag, never left out (D139).")


class Budget(_Strict):
    currency: Literal["USD"]
    amount_minor: int = Field(ge=1, le=2**53 - 1)


class SetTargetsRequest(_Strict):
    """D141's three optional targets; an absent or null target is not set."""

    format: Literal[1]
    budget: Budget | None = None
    carbon_kg: int | None = Field(default=None, ge=1, le=2**53 - 1)
    wall_u_value_w_m2_k: float | None = Field(default=None, gt=0, le=10)


class TargetsSet(_Strict):
    targets_id: str
    version: int
    set_at: str


class StoredTargets(_Strict):
    targets_id: str
    version: int
    targets: SetTargetsRequest
    set_by: str
    set_at: str


class TargetsResponse(_Strict):
    targets: StoredTargets | None


class ComparisonTargets(_Strict):
    targets_id: str
    version: int
    targets: SetTargetsRequest


class Comparison(_Strict):
    """D139's side-by-side comparison, derived on request and never stored (ALT-001 §8)."""

    project_id: str
    head_revision_id: str
    columns: list[ComparisonColumn] = Field(description="Column 0 is the current design; then up to three open alternatives.")
    lowest_cost: Lowest | None = Field(description="Null with fewer than two columns.")
    lowest_carbon: Lowest | None
    targets: ComparisonTargets | None
    warnings: list[PreviewWarning]


class ReadinessTable(_Strict):
    kind: Literal["prices", "carbon", "design_values", "dead_loads", "analysis"]
    table: str
    version: str
    test_values: bool


class ReadinessSiteResult(_Strict):
    status: str
    reason: str | None
    provider: str
    test_values: bool


class ReadinessSite(_Strict):
    set: bool
    snow: ReadinessSiteResult | None
    elevation: ReadinessSiteResult | None


class ReadinessItem(_Strict):
    source: Literal["cost", "carbon", "checks"]
    text: str
    key: str | None = None
    part: str | None = None
    category: str | None = None
    members: int | None = None
    status: str | None = Field(default=None, description="An artifact that could not be derived: its status.")


class DataReadiness(_Strict):
    """What a revision's figures still lack (ALT-001 §10; D172): what nobody has supplied."""

    project_id: str
    revision_id: str
    tables: list[ReadinessTable]
    site: ReadinessSite
    items: list[ReadinessItem]
