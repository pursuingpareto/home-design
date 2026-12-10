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
    """One step of an `ApplyProposal` (MODEL-007 §6): `args` as stored, so a step reference stays `{"created_by_step": j}`."""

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
        description="`ApplyProposal` only: its steps in order, each with its own classification and `is_noop` (MODEL-007 §6); "
        "null for every other command.",
    )


class RevisionSummary(_Strict):
    revision_id: str
    parent_revision_id: str | None
    sequence: int
    created_at: str
    operation_id: str | None
    command_type: str | None
    proposal_id: str | None = Field(description="The proposal the committing `ApplyProposal` applied, or null (API-002 §10.1).")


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
ProposalStatus = Literal["open", "applied", "rejected", "superseded"]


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
