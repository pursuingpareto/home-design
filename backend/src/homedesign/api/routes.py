"""Routes (interfaces.md §5; API-001 §4; API-002 §6–§9). Parse, authenticate, authorize, call, map: no business logic."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse, Response

from homedesign.dependencies.envelope import ArtifactEnvelope, Manifest
from homedesign.model import codes
from homedesign.model.canonical import canonical_snapshot
from homedesign.model.codes import Stage
from homedesign.model.paths import render
from homedesign.model.schema import Snapshot
from homedesign.model.validation import ValidationResult, _Collector
from homedesign.project import AlternativeService, ComparisonService, ProjectService, ProposalService, ReadinessService
from homedesign.project.errors import CommandRejected

from .body import read_json
from .models import (
    AiStatus,
    AlternativeList,
    AlternativeRecord,
    AlternativeStepPreview,
    AlternativeStepPreviewRequest,
    AlternativeViews,
    AppendAlternativeStepRequest,
    Comparison,
    CreateAlternativeRequest,
    DataReadiness,
    DiscardAlternativeRequest,
    ReadyMadeOffers,
    RecreateAlternativeRequest,
    RemoveLastStepRequest,
    SetTargetsRequest,
    TargetsResponse,
    TargetsSet,
    CommitRequest,
    CreateProposalRequest,
    CarbonBookResponse,
    CarbonBookSet,
    CommitResponse,
    CreateProjectRequest,
    Command,
    ErrorEnvelope,
    PriceBookResponse,
    PriceBookSet,
    PreviewResponse,
    ProjectList,
    ProjectResponse,
    ProposalList,
    ProposalRecord,
    ProposalViews,
    RejectProposalRequest,
    RevisionList,
    SetSiteRequest,
    SetSiteResponse,
    SiteLookupStatus,
    SiteResponse,
)

router = APIRouter(prefix="/api/v1")
T = TypeVar("T")

# --- OpenAPI helpers ------------------------------------------------------------------


def _errors(*statuses: int) -> dict[int | str, dict[str, Any]]:
    described = {
        401: "Missing or unknown bearer token (UNAUTHORIZED).",
        404: "Project, revision, or artifact type not found, or not visible to the caller (D050).",
        409: "REVISION_CONFLICT, IDEMPOTENCY_CONFLICT, ALTERNATIVE_VERSION_CONFLICT, PREVIEW_INVALID, or PREVIEW_EXPIRED.",
        415: "The body is not application/json.",
        422: "VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details.",
        428: "PREVIEW_REQUIRED: a consequential command needs a preview token.",
        429: "AI_RATE_LIMITED: the caller's request limit is reached; `Retry-After` gives the seconds to wait (D095, D104).",
        503: "AI_UNAVAILABLE: no AI engine is configured, the provider failed, or the 60 s deadline passed (D095, D111).",
    }
    responses: dict[int | str, dict[str, Any]] = {s: {"model": ErrorEnvelope, "description": described[s]} for s in statuses}
    responses["default"] = {"model": ErrorEnvelope, "description": "Any other error, including 500 INTERNAL."}
    return responses


def _body(component: str, description: str) -> dict[str, Any]:
    schema = {"$ref": f"#/components/schemas/{component}"}
    return {"requestBody": {"required": True, "description": description, "content": {"application/json": {"schema": schema}}}}


REQUEST_COMPONENTS = (Command, CreateProjectRequest, CommitRequest, CreateProposalRequest, RejectProposalRequest, SetSiteRequest,
                      CreateAlternativeRequest, AlternativeStepPreviewRequest, AppendAlternativeStepRequest, RemoveLastStepRequest,
                      DiscardAlternativeRequest, RecreateAlternativeRequest, SetTargetsRequest)  # added by openapi.py

# --- plumbing -------------------------------------------------------------------------


def _service(request: Request) -> ProjectService:
    return request.app.state.service


def _proposals(request: Request) -> ProposalService:
    return request.app.state.proposals


def _alternatives(request: Request) -> AlternativeService:
    return request.app.state.alternatives


def _comparison(request: Request) -> ComparisonService:
    return request.app.state.comparison


def _readiness(request: Request) -> ReadinessService:
    return request.app.state.readiness


async def _run(fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """Services are synchronous (psycopg 3 sync); keep them off the event loop."""
    return await run_in_threadpool(fn, *args, **kwargs)


def _actor(request: Request) -> str:
    return request.app.state.authenticator.authenticate(request)


async def _owner(request: Request, project_id: str) -> str:
    """Authenticate, then authorize before any other service call (D050)."""
    actor = _actor(request)
    await _run(_service(request).require_owner, project_id, actor)
    return actor


def _now(request: Request):
    return request.app.state.clock()


def _commit_body(value: Any) -> tuple[Any, str | None]:
    """`{command, preview_token?}`. Wrapper paths are body-relative; command paths stay envelope-relative (§7.1)."""
    out = _Collector()
    if not isinstance(value, dict):
        out.add("", codes.WRONG_TYPE, "The body must be an object.")
    else:
        if "command" not in value:
            out.add("command", codes.MISSING_FIELD, "Field is required.")
        token = value.get("preview_token")
        if token is not None and not isinstance(token, str):
            out.add("preview_token", codes.WRONG_TYPE, "Expected a string.", token)
        for key in value:
            if key not in ("command", "preview_token"):
                out.add(render([key]), codes.UNKNOWN_FIELD, "Unknown field.")
    result: ValidationResult | None = out.result(Stage.SYNTACTIC)
    if result is not None:
        raise CommandRejected(result)
    return value["command"], value.get("preview_token")


# --- routes ---------------------------------------------------------------------------


@router.post(
    "/projects",
    status_code=201,
    operation_id="createProject",
    summary="Create a reference project (interfaces.md §2, §4)",
    responses={201: {"model": CommitResponse, "description": "Created."}, 200: {"model": CommitResponse, "description": "Idempotent retry (`replayed: true`)."}, **_errors(401, 409, 415, 422)},
    openapi_extra=_body("CreateProjectRequest", "The creation envelope."),
)
async def create_project(request: Request) -> Response:
    actor = _actor(request)
    command = await read_json(request)
    result = await _run(_service(request).create_project, command, actor_id=actor, now=_now(request))
    return JSONResponse(result.body(), status_code=result.http_status)


@router.get(
    "/projects",
    operation_id="listProjects",
    summary="The caller's own projects, newest first (UI-001 §8.1)",
    responses={200: {"model": ProjectList, "description": "The projects."}, **_errors(401)},
)
async def list_projects(request: Request) -> Response:
    actor = _actor(request)
    return JSONResponse({"projects": await _run(_service(request).list_projects, actor)})


@router.get(
    "/projects/{project_id}",
    operation_id="getProject",
    summary="Project metadata, head, and the caller's permissions",
    responses={200: {"model": ProjectResponse, "description": "The project."}, **_errors(401, 404)},
)
async def get_project(request: Request, project_id: str) -> Response:
    await _owner(request, project_id)
    project = await _run(_service(request).get_project, project_id)
    return JSONResponse(project | {"permissions": ["read", "write"]})  # owner in VS-01 (D050)


@router.post(
    "/projects/{project_id}/commands/preview",
    operation_id="previewCommand",
    summary="Preview a command without writing anything (interfaces.md §3)",
    responses={200: {"model": PreviewResponse, "description": "The proposed change and a preview token."}, **_errors(401, 404, 409, 415, 422)},
    openapi_extra=_body("Command", "A command envelope."),
)
async def preview_command(request: Request, project_id: str) -> Response:
    actor = await _owner(request, project_id)
    command = await read_json(request)
    result = await _run(_service(request).preview, project_id, command, actor_id=actor, now=_now(request))
    return JSONResponse(result.body)


@router.post(
    "/projects/{project_id}/commands/commit",
    status_code=201,
    operation_id="commitCommand",
    summary="Commit a command (interfaces.md §4)",
    responses={
        201: {"model": CommitResponse, "description": "A new revision."},
        200: {"model": CommitResponse, "description": "A no-op (D045) or an idempotent retry (`replayed: true`)."},
        **_errors(401, 404, 409, 415, 422, 428),
    },
    openapi_extra=_body("CommitRequest", "The command and, when required, its preview token."),
)
async def commit_command(request: Request, project_id: str) -> Response:
    actor = await _owner(request, project_id)
    command, token = _commit_body(await read_json(request))
    result = await _run(_service(request).commit, project_id, command, token, actor_id=actor, now=_now(request))
    return JSONResponse(result.body(), status_code=result.http_status)


@router.get(
    "/projects/{project_id}/revisions",
    operation_id="listRevisions",
    summary="Revision history, ordered by sequence",
    responses={200: {"model": RevisionList, "description": "The revisions."}, **_errors(401, 404)},
)
async def list_revisions(request: Request, project_id: str) -> Response:
    await _owner(request, project_id)
    return JSONResponse({"revisions": await _run(_service(request).list_revisions, project_id)})


@router.get(
    "/projects/{project_id}/revisions/{revision_id}",
    operation_id="getRevision",
    summary="An immutable snapshot, as its RFC 8785 canonical bytes (D029, D030)",
    responses={200: {"model": Snapshot, "description": "The snapshot."}, **_errors(401, 404)},
)
async def get_revision(request: Request, project_id: str, revision_id: str) -> Response:
    await _owner(request, project_id)
    snapshot = await _run(_service(request).get_revision, project_id, revision_id)
    return Response(canonical_snapshot(snapshot), media_type="application/json")


@router.get(
    "/projects/{project_id}/artifacts",
    operation_id="getArtifactManifest",
    summary="Artifact status manifest (artifacts.md §3); the head when revision_id is omitted",
    responses={200: {"model": Manifest, "description": "The manifest."}, **_errors(401, 404)},
)
async def get_manifest(request: Request, project_id: str, revision_id: str | None = None) -> Response:
    await _owner(request, project_id)
    return JSONResponse(await _run(_service(request).artifacts.manifest, project_id, revision_id))


@router.get(
    "/projects/{project_id}/artifacts/{artifact_type}",
    operation_id="getArtifact",
    summary="One derived artifact (artifacts.md §2); derived on read when missing or stale",
    responses={
        200: {"model": ArtifactEnvelope, "description": "CURRENT, UNAVAILABLE (partial payload when provided), or FAILED (with error)."},
        202: {"model": ArtifactEnvelope, "description": "MISSING: no registered derivation; no payload."},
        **_errors(401, 404),
    },
)
async def get_artifact(request: Request, project_id: str, artifact_type: str, revision_id: str | None = None) -> Response:
    await _owner(request, project_id)
    envelope = await _run(_service(request).artifacts.get_artifact, project_id, artifact_type, revision_id, now=_now(request))
    return JSONResponse(envelope, status_code=202 if envelope["status"] == "MISSING" else 200)


@router.put(
    "/projects/{project_id}/price-book",
    status_code=201,
    operation_id="setPriceBook",
    summary="Set a new price-book version: the owner's overrides, format 2 only (artifacts.md §8.2; EST-002 §7.3)",
    responses={201: {"model": PriceBookSet, "description": "The new version."}, **_errors(401, 404, 415, 422)},
    openapi_extra=_body("PriceBook", "The price book, format 2. A VS-01 book (no format) is refused."),
)
async def set_price_book(request: Request, project_id: str) -> Response:
    actor = await _owner(request, project_id)
    book = await read_json(request)
    result = await _run(_service(request).set_price_book, project_id, book, actor_id=actor, now=_now(request))
    return JSONResponse(result, status_code=201)


@router.get(
    "/projects/{project_id}/price-book",
    operation_id="getPriceBook",
    summary="The current price book, or null",
    responses={200: {"model": PriceBookResponse, "description": "The current version."}, **_errors(401, 404)},
)
async def get_price_book(request: Request, project_id: str) -> Response:
    await _owner(request, project_id)
    return JSONResponse({"price_book": await _run(_service(request).get_price_book, project_id)})


@router.put(
    "/projects/{project_id}/carbon-book",
    status_code=201,
    operation_id="setCarbonBook",
    summary="Set a new carbon-book version: the owner's carbon factors (artifacts.md §8B; ENV-001 §8; D167)",
    responses={201: {"model": CarbonBookSet, "description": "The new version."}, **_errors(401, 404, 415, 422)},
    openapi_extra=_body("CarbonBook", "The carbon book, format 1."),
)
async def set_carbon_book(request: Request, project_id: str) -> Response:
    actor = await _owner(request, project_id)
    book = await read_json(request)
    result = await _run(_service(request).set_carbon_book, project_id, book, actor_id=actor, now=_now(request))
    return JSONResponse(result, status_code=201)


@router.get(
    "/projects/{project_id}/carbon-book",
    operation_id="getCarbonBook",
    summary="The current carbon book, or null",
    responses={200: {"model": CarbonBookResponse, "description": "The current version."}, **_errors(401, 404)},
)
async def get_carbon_book(request: Request, project_id: str) -> Response:
    await _owner(request, project_id)
    return JSONResponse({"carbon_book": await _run(_service(request).get_carbon_book, project_id)})


# --- proposals (API-002; ai-proposals.md §8) --------------------------------------------------------------


@router.post(
    "/projects/{project_id}/proposals",
    status_code=201,
    operation_id="createProposal",
    summary="Ask the AI for a proposal; stores and returns its record whatever the outcome (API-002 §6)",
    responses={
        201: {"model": ProposalRecord, "description": "The new record (`proposal`, `no_change`, or `invalid`)."},
        200: {"model": ProposalRecord, "description": "An idempotent retry with the same `request_key` (`replayed: true`, D109)."},
        **_errors(401, 404, 409, 415, 422, 429, 503),
    },
    openapi_extra=_body("CreateProposalRequest", "The request in words."),
)
async def create_proposal(request: Request, project_id: str) -> Response:
    actor = await _owner(request, project_id)
    body = await read_json(request)
    clock = request.app.state.clock
    status, record = await _run(_proposals(request).create, project_id, body, actor_id=actor, clock=clock)
    return JSONResponse(record, status_code=status)


@router.get(
    "/projects/{project_id}/proposals",
    operation_id="listProposals",
    summary="Proposal summaries, newest first (API-002 §7.2)",
    responses={200: {"model": ProposalList, "description": "One page."}, **_errors(401, 404, 422)},
)
async def list_proposals(request: Request, project_id: str, limit: str | None = None, before: str | None = None) -> Response:
    await _owner(request, project_id)
    return JSONResponse(await _run(_proposals(request).list, project_id, limit, before))


@router.get(
    "/projects/{project_id}/proposals/{proposal_id}",
    operation_id="getProposal",
    summary="A proposal record with its derived status (API-002 §7.1)",
    responses={200: {"model": ProposalRecord, "description": "The record."}, **_errors(401, 404)},
)
async def get_proposal(request: Request, project_id: str, proposal_id: str) -> Response:
    await _owner(request, project_id)
    return JSONResponse(await _run(_proposals(request).get, project_id, proposal_id))


@router.post(
    "/projects/{project_id}/proposals/{proposal_id}/reject",
    operation_id="rejectProposal",
    summary="Reject an open proposal (API-002 §7.3); a repeated reject returns the record unchanged",
    responses={200: {"model": ProposalRecord, "description": "The record, now `rejected`."}, **_errors(401, 404, 415, 422)},
    openapi_extra=_body("RejectProposalRequest", "An empty object."),
)
async def reject_proposal(request: Request, project_id: str, proposal_id: str) -> Response:
    actor = await _owner(request, project_id)
    body = await read_json(request)
    return JSONResponse(await _run(_proposals(request).reject, project_id, proposal_id, body, actor_id=actor, now=_now(request)))


@router.get(
    "/projects/{project_id}/proposals/{proposal_id}/views",
    operation_id="getProposalViews",
    summary="The candidate's plan2d and mesh3d, on the proposal's base, not stored (API-002 §8; D094)",
    responses={200: {"model": ProposalViews, "description": "Both views."}, **_errors(401, 404, 422)},
)
async def get_proposal_views(request: Request, project_id: str, proposal_id: str, command_id: str | None = None) -> Response:
    actor = await _owner(request, project_id)
    return JSONResponse(await _run(_proposals(request).views, project_id, proposal_id, command_id, actor_id=actor, now=_now(request)))


@router.get(
    "/ai",
    operation_id="getAiStatus",
    summary="Whether the AI is available and which provider and model it uses (API-002 §9.1; D111)",
    responses={200: {"model": AiStatus, "description": "The status."}, **_errors(401)},
)
async def get_ai_status(request: Request) -> Response:
    _actor(request)
    return JSONResponse(request.app.state.ai_status)


# --- the private site (SITE-001 §6; analysis.md §2) ------------------------------------------------------


@router.put(
    "/projects/{project_id}/site",
    operation_id="setSite",
    summary="Set or replace the project's private site and look up its snow load and elevation once (SITE-001 §6.1)",
    responses={
        200: {"model": SetSiteResponse, "description": "The stored site. A failed lookup is a stored `not_available` result, never an error."},
        **_errors(401, 404, 415, 422),
        429: {"model": ErrorEnvelope, "description": "SITE_LOOKUP_LIMITED: the caller's site-lookup limit is reached; `Retry-After` gives the seconds to wait; nothing is stored (D145)."},
    },
    openapi_extra=_body("SetSiteRequest", "The site's coordinates."),
)
async def set_site(request: Request, project_id: str) -> Response:
    actor = await _owner(request, project_id)
    body = await read_json(request)
    return JSONResponse(await _run(_service(request).set_site, project_id, body, actor_id=actor, now=_now(request)))


@router.get(
    "/projects/{project_id}/site",
    operation_id="getSite",
    summary="The project's private site, or null (SITE-001 §6.2)",
    responses={200: {"model": SiteResponse, "description": "The site."}, **_errors(401, 404)},
)
async def get_site(request: Request, project_id: str) -> Response:
    await _owner(request, project_id)
    return JSONResponse({"site": await _run(_service(request).get_site, project_id)})


@router.delete(
    "/projects/{project_id}/site",
    status_code=204,
    operation_id="deleteSite",
    summary="Delete the project's site and its results; a repeated delete is harmless (SITE-001 §6.3)",
    responses={204: {"description": "Deleted, or there was no site."}, **_errors(401, 404)},
)
async def delete_site(request: Request, project_id: str) -> Response:
    actor = await _owner(request, project_id)
    await _run(_service(request).delete_site, project_id, actor_id=actor)
    return Response(status_code=204)


@router.get(
    "/site-lookup",
    operation_id="getSiteLookupStatus",
    summary="Which services the site lookup uses, for the disclosure, and its limit (SITE-001 §6.5)",
    responses={200: {"model": SiteLookupStatus, "description": "The status."}, **_errors(401)},
)
async def get_site_lookup_status(request: Request) -> Response:
    _actor(request)
    return JSONResponse(_service(request).site_status())


# --- alternatives, the comparison, targets, data readiness (ALT-001; alternatives.md) -------------------------------------

_ALT = "/projects/{project_id}/alternatives"


@router.post(
    _ALT,
    status_code=201,
    operation_id="createAlternative",
    summary="Create an alternative on the current design: empty, ready-made, or kept from an open proposal (ALT-001 §5.1)",
    responses={
        201: {"model": AlternativeRecord, "description": "The new alternative."},
        200: {"model": AlternativeRecord, "description": "An idempotent retry with the same `request_key` (`replayed: true`)."},
        **_errors(401, 404, 409, 415, 422),
    },
    openapi_extra=_body("CreateAlternativeRequest", "The label and the origin."),
)
async def create_alternative(request: Request, project_id: str) -> Response:
    actor = await _owner(request, project_id)
    body = await read_json(request)
    status, record = await _run(_alternatives(request).create, project_id, body, actor_id=actor, now=_now(request))
    return JSONResponse(record, status_code=status)


@router.get(
    _ALT,
    operation_id="listAlternatives",
    summary="Alternative summaries, newest first, every status (ALT-001 §11)",
    responses={200: {"model": AlternativeList, "description": "One page."}, **_errors(401, 404, 422)},
)
async def list_alternatives(request: Request, project_id: str, limit: str | None = None, before: str | None = None) -> Response:
    await _owner(request, project_id)
    return JSONResponse(await _run(_alternatives(request).list, project_id, limit, before))


@router.get(
    _ALT + "/ready-made",
    operation_id="getReadyMadeAlternatives",
    summary="The ready-made switches that change the current design, with their steps (ALT-001 §5.5)",
    responses={200: {"model": ReadyMadeOffers, "description": "The offers."}, **_errors(401, 404)},
)
async def get_ready_made(request: Request, project_id: str) -> Response:
    await _owner(request, project_id)
    return JSONResponse(await _run(_alternatives(request).ready_made, project_id))


@router.get(
    _ALT + "/{alternative_id}",
    operation_id="getAlternative",
    summary="An alternative with one version's steps (the latest by default) and its derived status (ALT-001 §11)",
    responses={200: {"model": AlternativeRecord, "description": "The record."}, **_errors(401, 404, 422)},
)
async def get_alternative(request: Request, project_id: str, alternative_id: str, version: str | None = None) -> Response:
    await _owner(request, project_id)
    return JSONResponse(await _run(_alternatives(request).get, project_id, alternative_id, version))


@router.post(
    _ALT + "/{alternative_id}/steps/preview",
    operation_id="previewAlternativeStep",
    summary="Preview one step on the alternative's candidate, as if sent alone; writes nothing, issues no token (ALT-001 §5.2)",
    responses={200: {"model": AlternativeStepPreview, "description": "The preview body."}, **_errors(401, 404, 415, 422)},
    openapi_extra=_body("AlternativeStepPreviewRequest", "The version and the step."),
)
async def preview_alternative_step(request: Request, project_id: str, alternative_id: str) -> Response:
    await _owner(request, project_id)
    body = await read_json(request)
    return JSONResponse(await _run(_alternatives(request).preview_step, project_id, alternative_id, body, now=_now(request)))


@router.post(
    _ALT + "/{alternative_id}/steps",
    status_code=201,
    operation_id="appendAlternativeStep",
    summary="Append a step: validated on the candidate, stored as the next version (ALT-001 §5.2)",
    responses={
        201: {"model": AlternativeRecord, "description": "The record at its new version."},
        200: {"model": AlternativeRecord, "description": "An idempotent retry (`replayed: true`)."},
        **_errors(401, 404, 409, 415, 422),
    },
    openapi_extra=_body("AppendAlternativeStepRequest", "The key, the version the editor read, and the step."),
)
async def append_alternative_step(request: Request, project_id: str, alternative_id: str) -> Response:
    actor = await _owner(request, project_id)
    body = await read_json(request)
    status, record = await _run(_alternatives(request).append, project_id, alternative_id, body, actor_id=actor, now=_now(request))
    return JSONResponse(record, status_code=status)


@router.post(
    _ALT + "/{alternative_id}/steps/remove-last",
    status_code=201,
    operation_id="removeLastAlternativeStep",
    summary="Store the next version without the last step (ALT-001 §6.4; D170)",
    responses={
        201: {"model": AlternativeRecord, "description": "The record at its new version."},
        200: {"model": AlternativeRecord, "description": "An idempotent retry (`replayed: true`)."},
        **_errors(401, 404, 409, 415, 422),
    },
    openapi_extra=_body("RemoveLastStepRequest", "The key and the version the editor read."),
)
async def remove_last_alternative_step(request: Request, project_id: str, alternative_id: str) -> Response:
    actor = await _owner(request, project_id)
    body = await read_json(request)
    status, record = await _run(_alternatives(request).remove_last, project_id, alternative_id, body, actor_id=actor, now=_now(request))
    return JSONResponse(record, status_code=status)


@router.post(
    _ALT + "/{alternative_id}/discard",
    operation_id="discardAlternative",
    summary="Discard an open or out-of-date alternative; a repeated discard returns the record unchanged (ALT-001 §6.3)",
    responses={200: {"model": AlternativeRecord, "description": "The record, now `discarded`."}, **_errors(401, 404, 415, 422)},
    openapi_extra=_body("DiscardAlternativeRequest", "An empty object."),
)
async def discard_alternative(request: Request, project_id: str, alternative_id: str) -> Response:
    actor = await _owner(request, project_id)
    body = await read_json(request)
    return JSONResponse(await _run(_alternatives(request).discard, project_id, alternative_id, body, actor_id=actor, now=_now(request)))


@router.post(
    _ALT + "/{alternative_id}/recreate",
    status_code=201,
    operation_id="recreateAlternative",
    summary="Recreate an out-of-date alternative on the current design, all steps or nothing (ALT-001 §6.2; D171)",
    responses={
        201: {"model": AlternativeRecord, "description": "The new alternative (origin `recreated`)."},
        200: {"model": AlternativeRecord, "description": "An idempotent retry (`replayed: true`)."},
        **_errors(401, 404, 409, 415, 422),
    },
    openapi_extra=_body("RecreateAlternativeRequest", "The key and an optional new label."),
)
async def recreate_alternative(request: Request, project_id: str, alternative_id: str) -> Response:
    actor = await _owner(request, project_id)
    body = await read_json(request)
    status, record = await _run(_alternatives(request).recreate, project_id, alternative_id, body, actor_id=actor, now=_now(request))
    return JSONResponse(record, status_code=status)


@router.get(
    _ALT + "/{alternative_id}/snapshot",
    operation_id="getAlternativeSnapshot",
    summary="The alternative's candidate snapshot, as RFC 8785 canonical bytes; not a stored revision (ALT-001 §8.7)",
    responses={200: {"model": Snapshot, "description": "The candidate."}, **_errors(401, 404, 422)},
)
async def get_alternative_snapshot(request: Request, project_id: str, alternative_id: str, version: str | None = None) -> Response:
    await _owner(request, project_id)
    data = await _run(_alternatives(request).snapshot, project_id, alternative_id, version, now=_now(request))
    return Response(data, media_type="application/json")


@router.get(
    _ALT + "/{alternative_id}/views",
    operation_id="getAlternativeViews",
    summary="The candidate's plan2d and mesh3d, not stored (ALT-001 §8.7; D094, D117)",
    responses={200: {"model": AlternativeViews, "description": "Both views."}, **_errors(401, 404, 422)},
)
async def get_alternative_views(request: Request, project_id: str, alternative_id: str, version: str | None = None) -> Response:
    await _owner(request, project_id)
    return JSONResponse(await _run(_alternatives(request).views, project_id, alternative_id, version, now=_now(request)))


@router.get(
    _ALT + "/{alternative_id}/artifacts/{artifact_type}",
    operation_id="getAlternativeArtifact",
    summary="One artifact of the candidate, not stored, `head: false`: the comparison's detailed view (ALT-001 §8.7)",
    responses={200: {"model": ArtifactEnvelope, "description": "The envelope."}, **_errors(401, 404, 422)},
)
async def get_alternative_artifact(request: Request, project_id: str, alternative_id: str, artifact_type: str,
                                   version: str | None = None) -> Response:
    await _owner(request, project_id)
    return JSONResponse(await _run(_alternatives(request).artifact, project_id, alternative_id, artifact_type, version, now=_now(request)))


@router.get(
    "/projects/{project_id}/comparison",
    operation_id="getComparison",
    summary="The current design beside up to three open alternatives, derived on request and never stored (ALT-001 §8; D139)",
    responses={200: {"model": Comparison, "description": "The comparison."}, **_errors(401, 404, 422)},
)
async def get_comparison(request: Request, project_id: str, alternatives: str | None = None) -> Response:
    actor = await _owner(request, project_id)
    return JSONResponse(await _run(_comparison(request).compare, project_id, alternatives, actor_id=actor, now=_now(request)))


@router.put(
    "/projects/{project_id}/targets",
    status_code=201,
    operation_id="setTargets",
    summary="Set a new version of the owner's targets: compared, never enforced; not a command (ALT-001 §9; D141)",
    responses={201: {"model": TargetsSet, "description": "The new version."}, **_errors(401, 404, 415, 422)},
    openapi_extra=_body("SetTargetsRequest", "The targets, format 1."),
)
async def set_targets(request: Request, project_id: str) -> Response:
    actor = await _owner(request, project_id)
    body = await read_json(request)
    return JSONResponse(await _run(_comparison(request).set_targets, project_id, body, actor_id=actor, now=_now(request)), status_code=201)


@router.get(
    "/projects/{project_id}/targets",
    operation_id="getTargets",
    summary="The current targets, or null",
    responses={200: {"model": TargetsResponse, "description": "The current version."}, **_errors(401, 404)},
)
async def get_targets(request: Request, project_id: str) -> Response:
    await _owner(request, project_id)
    return JSONResponse(await _run(_comparison(request).get_targets, project_id))


@router.get(
    "/projects/{project_id}/data-readiness",
    operation_id="getDataReadiness",
    summary="What a revision's figures still lack: missing prices, carbon factors, and check inputs, and which tables hold test values "
            "(ALT-001 §10; D172)",
    responses={200: {"model": DataReadiness, "description": "The list."}, **_errors(401, 404)},
)
async def get_data_readiness(request: Request, project_id: str, revision_id: str | None = None) -> Response:
    await _owner(request, project_id)
    return JSONResponse(await _run(_readiness(request).get, project_id, revision_id, now=_now(request)))
