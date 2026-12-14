"""Alternatives: change sets on a base revision, built, kept, compared, and chosen (ALT-001; D138, D140, D169–D171).

An alternative is project data outside the model, append-only like proposals: a record, versions of up to 20
stored steps, and at most one closing event (``chosen`` or ``discarded``). Its status is derived on read (§4).
Its **candidate** is its latest version's steps run by ``run_steps`` on its base, with step IDs minted from the
alternative (§5.3), so a record it creates has one ID in the editor, the comparison, and the revision that
choosing it creates. Nothing here writes a revision, an operation, or an artifact; only the commit of an
``ApplyAlternative`` (``ProjectService``) does, through ``StoreAlternativeSource``.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any

from homedesign.model import codes
from homedesign.model.canonical import canonical_snapshot, fingerprint
from homedesign.model.codes import Stage
from homedesign.model.commands import AlternativeInput, alternative_steps_id, created_ids, run_steps, version_conflict, with_references
from homedesign.model.commands.envelope import reject
from homedesign.model.commands.proposal import AI_GENERATED_WARNING
from homedesign.model.commands.propose import WARNINGS
from homedesign.model.connections import ALTERNATIVES, DEFAULTS, JUNCTION_CLASSES
from homedesign.model.limits import PROPOSAL_MAX_STEPS
from homedesign.model.paths import is_canonical_uuid, render
from homedesign.model.schema import Snapshot
from homedesign.model.validation import _Collector

from .errors import CommandRejected, IdempotencyConflict, NotFound, ProjectError
from .loading import load_snapshot
from .proposals import derive_status as proposal_status
from .store import AlternativeEventRow, AlternativeRow, AlternativeVersionRow, ProposalEventRow
from .timefmt import format_timestamp

if TYPE_CHECKING:
    from .service import ProjectService

log = logging.getLogger("homedesign.project.alternatives")

OPEN_LIMIT = 3  # D169: open alternatives per project
LABEL_MAX = 80
LIST_LIMIT_DEFAULT, LIST_LIMIT_MAX = 50, 100  # as the proposals' list (API-002 §7.2)
ORIGINS = ("user", "proposal", "ready_made", "recreated")
READY_MADE = ("other_wall_assembly", "engineered_connections", "traditional_connections")
VIEW_TYPES = ("plan2d", "mesh3d")  # D094, D117
FAMILY_LABELS = {"STRAW_BALE": "Straw bale walls", "STUD_INFILL": "Stud infill walls"}  # §5.5; UI-007 may word them otherwise


# --- status (§4) ------------------------------------------------------------------------------------------------


def derive_status(row: AlternativeRow, event: AlternativeEventRow | None, head_revision_id: str) -> str:
    """``chosen``, ``discarded``, ``out_of_date``, or ``open``, in that order. The head only moves forward, so an
    out-of-date alternative never becomes open again."""
    if event is not None:
        return event.kind
    return "open" if row.base_revision_id == head_revision_id else "out_of_date"


def _warnings(row: AlternativeRow) -> list[dict[str, str]]:
    extra = (AI_GENERATED_WARNING,) if row.origin == "proposal" else ()  # §5.4: its steps were written by an AI (D092)
    return [dict(w) for w in (*WARNINGS, *extra)]


def _origin(row: AlternativeRow) -> dict[str, Any]:
    origin: dict[str, Any] = {"kind": row.origin}
    if row.origin == "proposal":
        origin["proposal_id"] = row.proposal_id
    elif row.origin == "ready_made":
        origin["ready_made"] = row.ready_made
    elif row.origin == "recreated":
        origin |= {"recreated_from": row.recreated_from, "recreated_from_version": row.recreated_from_version}
    return origin


def summary_body(row: AlternativeRow, latest: AlternativeVersionRow, event: AlternativeEventRow | None, head_revision_id: str) -> dict[str, Any]:
    """A list entry (§11): the record without its steps."""
    status = derive_status(row, event, head_revision_id)
    return {
        "alternative_id": row.alternative_id,
        "project_id": row.project_id,
        "actor_id": row.actor_id,
        "request_key": row.request_key,
        "label": row.label,
        "base_revision_id": row.base_revision_id,
        "origin": _origin(row),
        "latest_version": latest.version,
        "step_count": len(latest.steps),
        "status": status,
        "revision_id": event.revision_id if event is not None and event.kind == "chosen" else None,
        "closed_at": format_timestamp(event.created_at) if event is not None else None,
        "warnings": _warnings(row),
        "created_at": format_timestamp(row.created_at),
    }


def record_body(row: AlternativeRow, version: AlternativeVersionRow, latest: AlternativeVersionRow, event: AlternativeEventRow | None,
                head_revision_id: str) -> dict[str, Any]:
    """The record (§11) at ``version``: its steps as stored, step references unresolved."""
    body = summary_body(row, latest, event, head_revision_id)
    return body | {"version": version.version, "steps": list(version.steps), "step_count": len(version.steps),
                   "change": version.change, "version_created_at": format_timestamp(version.created_at)}


# --- the step source (§7) ----------------------------------------------------------------------------------------


class StoreAlternativeSource:
    """Where ``ApplyAlternative`` reads an alternative: the store's records, through the preview's or commit's ``tx``."""

    records_in_store = True

    def get(self, tx: Any, project_id: str, alternative_id: str, version: int | None = None) -> AlternativeInput | None:
        row = tx.get_alternative(project_id, alternative_id)
        if row is None:
            return None
        latest = tx.get_alternative_version(alternative_id)
        named = latest if version is None else tx.get_alternative_version(alternative_id, version)
        return AlternativeInput(
            alternative_id=row.alternative_id,
            project_id=row.project_id,
            base_revision_id=row.base_revision_id,
            actor_id=row.actor_id,
            is_open=tx.get_alternative_event(alternative_id) is None,
            latest_version=latest.version,
            version_steps=None if named is None else list(named.steps),
            from_proposal=row.origin == "proposal",
        )


# --- request bodies (D035 stage 1) ---------------------------------------------------------------------------------


def _rejected(path: str, code: str, message: str, value: Any = None) -> CommandRejected:
    return CommandRejected(reject(path, code, message, value))


def _fields(out: _Collector, body: Any, allowed: tuple[str, ...], required: tuple[str, ...]) -> bool:
    if not isinstance(body, dict):
        out.add("", codes.WRONG_TYPE, "The body must be an object.")
        return False
    for key in body:
        if key not in allowed:
            out.add(render([key]), codes.UNKNOWN_FIELD, "Unknown field.")
    for key in required:
        if key not in body:
            out.add(key, codes.MISSING_FIELD, "Field is required.")
    return True


def _uuid_field(out: _Collector, body: dict, key: str, prefix: str = "") -> None:
    value = body.get(key)
    if key in body and not isinstance(value, str):
        out.add(prefix + key, codes.WRONG_TYPE, "Expected a string.", value)
    elif key in body and not is_canonical_uuid(value):
        out.add(prefix + key, codes.INVALID_UUID, "Expected a canonical UUID.", value)


def _version_field(out: _Collector, body: dict, key: str = "version") -> None:
    value = body.get(key)
    if key in body and (type(value) is not int):
        out.add(key, codes.WRONG_TYPE, "Expected an integer.", value)
    elif key in body and value < 1:
        out.add(key, codes.OUT_OF_RANGE, "A version is 1 or more.", value)


def _label_field(out: _Collector, body: dict) -> None:
    value = body.get("label")
    if "label" not in body or value is None:
        return
    if not isinstance(value, str):
        out.add("label", codes.WRONG_TYPE, "Expected a string.", value)
    elif not value.strip():
        out.add("label", codes.EMPTY_TEXT, "The label has no text.")
    elif len(value.strip()) > LABEL_MAX:
        out.add("label", codes.PAYLOAD_LIMIT_EXCEEDED, f"A label has at most {LABEL_MAX} characters.", len(value.strip()))


def _raise(out: _Collector) -> None:
    if (result := out.result(Stage.SYNTACTIC)) is not None:
        raise CommandRejected(result)


@dataclass(frozen=True)
class CreateRequest:
    request_key: str
    label: str | None
    origin: dict[str, Any]

    def canonical(self) -> dict[str, Any]:
        return {"request_key": self.request_key, "label": self.label, "origin": self.origin}


def parse_create(body: Any) -> CreateRequest:
    """``{request_key, label?, origin}`` (§5.1, §11); ``label`` is required for ``user`` and ``ready_made``."""
    out = _Collector()
    if _fields(out, body, ("request_key", "label", "origin"), ("request_key", "origin")):
        _uuid_field(out, body, "request_key")
        _label_field(out, body)
        origin = body.get("origin")
        if "origin" in body:
            if not isinstance(origin, dict):
                out.add("origin", codes.WRONG_TYPE, "Expected an object.", origin)
            else:
                kind = origin.get("kind")
                allowed = {"user": (), "ready_made": ("ready_made",), "proposal": ("proposal_id",)}
                if "kind" not in origin:
                    out.add("origin.kind", codes.MISSING_FIELD, "Field is required.")
                elif kind not in allowed:  # `recreated` is made by the recreate route only (§6.2)
                    out.add("origin.kind", codes.INVALID_ENUM, "Expected user, ready_made, or proposal.", kind)
                else:
                    for key in origin:
                        if key != "kind" and key not in allowed[kind]:
                            out.add(render(["origin", key]), codes.UNKNOWN_FIELD, "Unknown field.")
                    for key in allowed[kind]:
                        if key not in origin:
                            out.add(f"origin.{key}", codes.MISSING_FIELD, "Field is required.")
                    if kind == "ready_made" and "ready_made" in origin and origin["ready_made"] not in READY_MADE:
                        out.add("origin.ready_made", codes.INVALID_ENUM, "Expected a ready-made kind.", origin["ready_made"])
                    if kind == "proposal":
                        _uuid_field(out, origin, "proposal_id", "origin.")
                    if kind in ("user", "ready_made") and body.get("label") is None:
                        out.add("label", codes.MISSING_FIELD, "A label is required.")
    _raise(out)
    label = body.get("label")
    return CreateRequest(body["request_key"], label.strip() if isinstance(label, str) else None, dict(body["origin"]))


def parse_append(body: Any) -> tuple[str, int, Any]:
    out = _Collector()
    if _fields(out, body, ("request_key", "version", "step"), ("request_key", "version", "step")):
        _uuid_field(out, body, "request_key")
        _version_field(out, body)
    _raise(out)
    return body["request_key"], body["version"], body["step"]


def parse_preview(body: Any) -> tuple[int, Any]:
    out = _Collector()
    if _fields(out, body, ("version", "step"), ("version", "step")):
        _version_field(out, body)
    _raise(out)
    return body["version"], body["step"]


def parse_remove_last(body: Any) -> tuple[str, int]:
    out = _Collector()
    if _fields(out, body, ("request_key", "version"), ("request_key", "version")):
        _uuid_field(out, body, "request_key")
        _version_field(out, body)
    _raise(out)
    return body["request_key"], body["version"]


def parse_recreate(body: Any) -> tuple[str, str | None]:
    out = _Collector()
    if _fields(out, body, ("request_key", "label"), ("request_key",)):
        _uuid_field(out, body, "request_key")
        _label_field(out, body)
    _raise(out)
    label = body.get("label")
    return body["request_key"], label.strip() if isinstance(label, str) else None


def parse_empty(body: Any) -> None:
    out = _Collector()
    _fields(out, body, (), ())
    _raise(out)


def parse_version_query(value: str | None) -> int | None:
    if value is None:
        return None
    if not (value.isascii() and value.isdigit()) or int(value) < 1:
        raise _rejected("version", codes.WRONG_TYPE, "Expected a version: an integer of 1 or more.", value)
    return int(value)


# --- ready-made alternatives (§5.5) ------------------------------------------------------------------------------------


def ready_made_offers(head: Snapshot) -> list[dict[str, Any]]:
    """The switches that change ``head``, each with its steps, computed from the head (never from a request)."""
    system = next(e for e in head.entities if e.kind == "WallSystem")
    frame = next(e for e in head.entities if e.kind == "FrameSystem")
    definitions = [e for e in head.entities if e.kind == "AssemblyDefinition"]
    offers: list[dict[str, Any]] = []
    other = next((d for d in definitions if d.id != system.default_assembly_definition_id), None)
    if other is not None:
        offers.append({"kind": "other_wall_assembly", "label": FAMILY_LABELS.get(other.family, other.label),
                       "steps": [{"type": "SetWallAssembly", "args": {"assembly_definition_id": other.id}}]})
    for kind, label, table in (("engineered_connections", "All engineered connections", ALTERNATIVES),
                               ("traditional_connections", "All traditional connections", DEFAULTS)):
        steps = [{"type": "SetConnectionType", "args": {"junction_class": c, "connection_type": table[c]}}
                 for c in JUNCTION_CLASSES if frame.connection_defaults[c] != table[c]]
        if steps:
            offers.append({"kind": kind, "label": label, "steps": steps})
    return offers


# --- the service ---------------------------------------------------------------------------------------------------------


def _project(tx, project_id: str, *, lock: bool):
    row = tx.get_project(project_id, lock=lock) if is_canonical_uuid(project_id) else None
    if row is None:
        raise NotFound("Project not found.")
    return row


def _found(tx, project_id: str, alternative_id: str) -> AlternativeRow:
    row = tx.get_alternative(project_id, alternative_id) if is_canonical_uuid(alternative_id) else None
    if row is None:
        raise NotFound("Alternative not found.")
    return row


@dataclass(frozen=True)
class Candidate:
    """An alternative's candidate at one version (§5.2): its base, its steps, and the snapshot they make."""

    row: AlternativeRow
    version: AlternativeVersionRow
    base: Snapshot
    snapshot: Snapshot  # the base itself when the version has no steps


class AlternativeService:
    """Create, list, read, edit, discard, recreate, and inspect alternatives (ALT-001 §5–§8). Callers authorize first (D050)."""

    def __init__(self, projects: ProjectService) -> None:
        self.projects = projects
        self.store = projects.store

    # --- candidates (§5.2, §5.3) ---

    @staticmethod
    def apply_id(row: AlternativeRow) -> str:
        return alternative_steps_id(row.project_id, row.actor_id, row.alternative_id)

    def _run(self, row: AlternativeRow, base: Snapshot, steps: list, at: str):
        return run_steps(base, steps, apply_command_id=self.apply_id(row), actor_id=row.actor_id, at=at)

    def candidate(self, project_id: str, alternative_id: str, version: int | None, *, now: datetime) -> Candidate:
        """The candidate of ``version`` (the latest when ``None``). Writes nothing."""
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            row = _found(tx, project_id, alternative_id)
            named = tx.get_alternative_version(alternative_id, version)
            if named is None:
                raise _rejected("version", codes.DANGLING_REFERENCE, "The alternative has no such version.", version)
            base = load_snapshot(tx, project_id, row.base_revision_id)
        return Candidate(row, named, base, self._snapshot(row, base, named.steps, format_timestamp(now)))

    def _snapshot(self, row: AlternativeRow, base: Snapshot, steps: list, at: str) -> Snapshot:
        if not steps:
            return base
        ran = self._run(row, base, list(steps), at)
        if not ran.accepted:  # records and revisions are immutable, and run_steps accepted these steps on this base
            raise ProjectError("A stored alternative no longer applies on its base.")
        return ran.candidate

    # --- create (§5.1, §5.4, §5.5) ---

    def create(self, project_id: str, body: Any, *, actor_id: str, now: datetime) -> tuple[int, dict[str, Any]]:
        request = parse_create(body)
        alternative_id = mint_alternative(project_id, actor_id, request.request_key)
        request_hash = fingerprint(request.canonical())
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=True)  # serializes with commits, keeps, and the limit
            existing = tx.find_alternative_by_key(project_id, actor_id, request.request_key)
            if existing is not None:
                return self._replay(tx, existing, request_hash, project.head_revision_id)
            self._check_limit(tx, project_id, project.head_revision_id)
            head = load_snapshot(tx, project_id, project.head_revision_id)
            kind = request.origin["kind"]
            label, steps = request.label, []
            proposal_id = ready = None
            if kind == "ready_made":
                ready = request.origin["ready_made"]
                offer = next((o for o in ready_made_offers(head) if o["kind"] == ready), None)
                if offer is None:
                    raise _rejected("origin.ready_made", codes.READY_MADE_NOT_OFFERED, "This switch would change nothing on the current design.", ready)
                steps = offer["steps"]
            elif kind == "proposal":
                proposal_id = request.origin["proposal_id"]
                proposal = tx.get_proposal(project_id, proposal_id)
                if proposal is None:
                    raise _rejected("origin.proposal_id", codes.DANGLING_REFERENCE, "No such proposal in this project.", proposal_id)
                status = proposal_status(proposal, tx.get_proposal_event(proposal_id), project.head_revision_id)["status"]
                if status != "open":
                    raise _rejected("origin.proposal_id", codes.PROPOSAL_NOT_OPEN, "Only an open proposal can be kept.", status or proposal.outcome)
                steps = list(proposal.steps)
                if label is None:
                    label = proposal.request_text.strip()[:LABEL_MAX]
            row = AlternativeRow(alternative_id, project_id, actor_id, request.request_key, request_hash, label or "", head.revision_id, kind,
                                 proposal_id, ready, None, None, now)
            self._insert(tx, row, steps, actor_id, now)
            if proposal_id is not None:  # D093's one closing event: the proposal says it was kept (D140)
                tx.insert_proposal_event(ProposalEventRow(str(uuid.uuid4()), proposal_id, project_id, "kept", actor_id, None, None, None, now,
                                                          alternative_id))
            body_out = self._body(tx, row, None, project.head_revision_id)
        log.info("alternative created: project=%s alternative=%s origin=%s steps=%d", project_id, alternative_id, kind, len(steps))
        return 201, body_out

    @staticmethod
    def _insert(tx, row: AlternativeRow, steps: list, actor_id: str, now: datetime) -> None:
        tx.insert_alternative(row)
        tx.insert_alternative_version(AlternativeVersionRow(row.alternative_id, 1, list(steps), "created", None, None, actor_id, now))

    def _check_limit(self, tx, project_id: str, head_revision_id: str) -> None:
        """D169: at most 3 open alternatives (status ``open``); out-of-date, chosen, and discarded ones do not count."""
        open_count = sum(1 for row, _, event in tx.list_alternatives(project_id) if derive_status(row, event, head_revision_id) == "open")
        if open_count >= OPEN_LIMIT:
            raise _rejected("", codes.ALTERNATIVE_LIMIT, f"At most {OPEN_LIMIT} open alternatives: discard one first.", OPEN_LIMIT)

    def _replay(self, tx, existing: AlternativeRow, request_hash: str, head_revision_id: str) -> tuple[int, dict[str, Any]]:
        if existing.request_hash != request_hash:
            raise IdempotencyConflict("request_key was already used for a different request.")
        return 200, self._body(tx, existing, None, head_revision_id) | {"replayed": True}

    @staticmethod
    def _body(tx, row: AlternativeRow, version: int | None, head_revision_id: str) -> dict[str, Any]:
        latest = tx.get_alternative_version(row.alternative_id)
        named = latest if version is None else tx.get_alternative_version(row.alternative_id, version)
        if named is None:
            raise _rejected("version", codes.DANGLING_REFERENCE, "The alternative has no such version.", version)
        return record_body(row, named, latest, tx.get_alternative_event(row.alternative_id), head_revision_id)

    # --- read, list (§11) ---

    def get(self, project_id: str, alternative_id: str, version: str | None = None) -> dict[str, Any]:
        number = parse_version_query(version)
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=False)
            row = _found(tx, project_id, alternative_id)
            return self._body(tx, row, number, project.head_revision_id)

    def list(self, project_id: str, limit: str | None = None, before: str | None = None) -> dict[str, Any]:
        out = _Collector()
        count = LIST_LIMIT_DEFAULT
        if limit is not None:
            if not (limit.isascii() and limit.isdigit()):
                out.add("limit", codes.WRONG_TYPE, "Expected an integer.", limit)
            else:
                count = int(limit)
        if before is not None and not is_canonical_uuid(before):
            out.add("before", codes.INVALID_UUID, "Expected a canonical UUID.", before)
        _raise(out)
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=False)
            position = None
            if before is not None:
                cursor = tx.get_alternative(project_id, before)
                if cursor is None:
                    raise _rejected("before", codes.DANGLING_REFERENCE, "No such alternative in this project.", before)
                position = cursor.log_position
            if not 1 <= count <= LIST_LIMIT_MAX:
                raise _rejected("limit", codes.OUT_OF_RANGE, f"limit is 1 to {LIST_LIMIT_MAX}.", count)
            rows = tx.list_alternatives(project_id, count + 1, position)
        page = rows[:count]
        return {
            "alternatives": [summary_body(row, latest, event, project.head_revision_id) for row, latest, event in page],
            "next_before": page[-1][0].alternative_id if len(rows) > count else None,
        }

    def ready_made(self, project_id: str) -> dict[str, Any]:
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=False)
            head = load_snapshot(tx, project_id, project.head_revision_id)
        return {"base_revision_id": head.revision_id, "offers": ready_made_offers(head)}

    # --- editing (§5.2, §5.3, §6.4) ---

    def _prepared(self, row: AlternativeRow, steps: list, step: Any) -> list:
        """The steps with ``step`` appended, its reference to a record an earlier step created stored as a step reference."""
        earlier = created_ids(row.project_id, row.actor_id, self.apply_id(row), steps)
        return [*steps, with_references(step, earlier)]

    def preview_step(self, project_id: str, alternative_id: str, body: Any, *, now: datetime) -> dict[str, Any]:
        """``propose`` of the step on the candidate of ``version``, exactly as if sent alone. Writes nothing, no token."""
        version, step = parse_preview(body)
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            row = _found(tx, project_id, alternative_id)
            named = tx.get_alternative_version(alternative_id, version)
            if named is None:
                raise _rejected("version", codes.DANGLING_REFERENCE, "The alternative has no such version.", version)
            base = load_snapshot(tx, project_id, row.base_revision_id)
        steps = self._prepared(row, list(named.steps), step)
        if len(steps) > PROPOSAL_MAX_STEPS:
            raise _rejected("steps", codes.PROPOSAL_STEP_COUNT, f"An alternative has at most {PROPOSAL_MAX_STEPS} steps (D092).", len(steps))
        ran = self._run(row, base, steps, format_timestamp(now))
        if not ran.accepted:
            raise CommandRejected(ran.rejection)
        before = self._snapshot(row, base, named.steps, format_timestamp(now))
        change = ran.last
        impacted = self.projects.artifacts.impact(project_id, before, change.candidate)
        return change.to_preview_dict() | {"impacted_artifacts": impacted}

    def append(self, project_id: str, alternative_id: str, body: Any, *, actor_id: str, now: datetime) -> tuple[int, dict[str, Any]]:
        request_key, version, step = parse_append(body)
        request_hash = fingerprint({"request_key": request_key, "version": version, "step": step})
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=True)
            row = _found(tx, project_id, alternative_id)
            replay = self._version_replay(tx, row, request_key, request_hash, project.head_revision_id)
            if replay is not None:
                return replay
            latest = self._editable(tx, row, version, project.head_revision_id)
            steps = self._prepared(row, list(latest.steps), step)
            if len(steps) > PROPOSAL_MAX_STEPS:
                raise _rejected("steps", codes.PROPOSAL_STEP_COUNT, f"An alternative has at most {PROPOSAL_MAX_STEPS} steps (D092).", len(steps))
            base = load_snapshot(tx, project_id, row.base_revision_id)
            ran = self._run(row, base, steps, format_timestamp(now))
            if not ran.accepted:
                raise CommandRejected(ran.rejection)
            if ran.last.is_noop:
                raise _rejected("step", codes.ALTERNATIVE_STEP_NOOP, "This step changes nothing on the alternative.")
            tx.insert_alternative_version(AlternativeVersionRow(alternative_id, latest.version + 1, steps, "appended", request_key, request_hash,
                                                                actor_id, now))
            body_out = self._body(tx, row, None, project.head_revision_id)
        return 201, body_out

    def remove_last(self, project_id: str, alternative_id: str, body: Any, *, actor_id: str, now: datetime) -> tuple[int, dict[str, Any]]:
        """D170: version + 1 holds the steps without the last; the rest were valid as a prefix, so nothing is validated again."""
        request_key, version = parse_remove_last(body)
        request_hash = fingerprint({"request_key": request_key, "version": version, "remove_last": True})
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=True)
            row = _found(tx, project_id, alternative_id)
            replay = self._version_replay(tx, row, request_key, request_hash, project.head_revision_id)
            if replay is not None:
                return replay
            latest = self._editable(tx, row, version, project.head_revision_id)
            if not latest.steps:
                raise _rejected("steps", codes.PROPOSAL_STEP_COUNT, "The alternative has no step to remove.", 0)
            tx.insert_alternative_version(AlternativeVersionRow(alternative_id, latest.version + 1, list(latest.steps[:-1]), "removed_last",
                                                                request_key, request_hash, actor_id, now))
            body_out = self._body(tx, row, None, project.head_revision_id)
        return 201, body_out

    def _version_replay(self, tx, row: AlternativeRow, request_key: str, request_hash: str, head: str) -> tuple[int, dict[str, Any]] | None:
        stored = tx.find_alternative_version_by_key(row.alternative_id, request_key)
        if stored is None:
            return None
        if stored.request_hash != request_hash:
            raise IdempotencyConflict("request_key was already used for a different request.")
        return 200, self._body(tx, row, stored.version, head) | {"replayed": True}

    @staticmethod
    def _editable(tx, row: AlternativeRow, version: int, head: str) -> AlternativeVersionRow:
        status = derive_status(row, tx.get_alternative_event(row.alternative_id), head)
        if status != "open":
            raise _rejected("", codes.ALTERNATIVE_NOT_OPEN, "Only an open alternative can be changed.", status)
        latest = tx.get_alternative_version(row.alternative_id)
        if version != latest.version:  # another tab changed it
            raise CommandRejected(version_conflict("version", latest.version))
        return latest

    # --- discard, recreate (§6.2, §6.3) ---

    def discard(self, project_id: str, alternative_id: str, body: Any, *, actor_id: str, now: datetime) -> dict[str, Any]:
        parse_empty(body)
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=True)
            row = _found(tx, project_id, alternative_id)
            event = tx.get_alternative_event(alternative_id)
            status = derive_status(row, event, project.head_revision_id)
            if status in ("open", "out_of_date"):
                tx.insert_alternative_event(AlternativeEventRow(str(uuid.uuid4()), alternative_id, project_id, "discarded", actor_id, None, None,
                                                                None, now))
            elif status == "chosen":
                raise _rejected("", codes.ALTERNATIVE_NOT_OPEN, "A chosen alternative cannot be discarded.", status)
            return self._body(tx, row, None, project.head_revision_id)  # a repeated discard is harmless

    def recreate(self, project_id: str, alternative_id: str, body: Any, *, actor_id: str, now: datetime) -> tuple[int, dict[str, Any]]:
        """D171: all or nothing. Every step of the latest version is run on the head, each validated again; nothing is applied."""
        request_key, label = parse_recreate(body)
        new_id = mint_alternative(project_id, actor_id, request_key)
        request_hash = fingerprint({"request_key": request_key, "label": label, "recreate": alternative_id})
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=True)
            existing = tx.find_alternative_by_key(project_id, actor_id, request_key)
            if existing is not None:
                return self._replay(tx, existing, request_hash, project.head_revision_id)
            row = _found(tx, project_id, alternative_id)
            status = derive_status(row, tx.get_alternative_event(alternative_id), project.head_revision_id)
            if status == "open":
                raise _rejected("", codes.ALTERNATIVE_NOT_OUT_OF_DATE, "The alternative is already on the current design.", status)
            if status != "out_of_date":
                raise _rejected("", codes.ALTERNATIVE_NOT_OPEN, "A chosen or discarded alternative cannot be recreated.", status)
            self._check_limit(tx, project_id, project.head_revision_id)
            latest = tx.get_alternative_version(alternative_id)
            head = load_snapshot(tx, project_id, project.head_revision_id)
            new = AlternativeRow(new_id, project_id, actor_id, request_key, request_hash, label or row.label, head.revision_id, "recreated", None,
                                 None, alternative_id, latest.version, now)
            if latest.steps:
                ran = self._run(new, head, list(latest.steps), format_timestamp(now))
                if not ran.accepted:  # the failing step's path (D100), so the user can rebuild from it
                    raise CommandRejected(ran.rejection)
            self._insert(tx, new, list(latest.steps), actor_id, now)
            body_out = self._body(tx, new, None, project.head_revision_id)
        return 201, body_out

    # --- the candidate's snapshot, views, and artifacts (§8.7) ---

    def snapshot(self, project_id: str, alternative_id: str, version: str | None, *, now: datetime) -> bytes:
        candidate = self.candidate(project_id, alternative_id, parse_version_query(version), now=now)
        return canonical_snapshot(candidate.snapshot)

    def views(self, project_id: str, alternative_id: str, version: str | None, *, now: datetime) -> dict[str, Any]:
        candidate = self.candidate(project_id, alternative_id, parse_version_query(version), now=now)
        envelopes = self.projects.artifacts.candidate_envelopes(project_id, candidate.snapshot, VIEW_TYPES, now=now, reuse=True)
        return {"alternative_id": alternative_id, "version": candidate.version.version, "base_revision_id": candidate.base.revision_id,
                "revision_id": candidate.snapshot.revision_id, **envelopes}

    def artifact(self, project_id: str, alternative_id: str, artifact_type: str, version: str | None, *, now: datetime) -> dict[str, Any]:
        from homedesign.dependencies.registry import ARTIFACT_TYPES

        if artifact_type not in ARTIFACT_TYPES:
            raise NotFound("Unknown artifact type.")
        candidate = self.candidate(project_id, alternative_id, parse_version_query(version), now=now)
        return self.projects.artifacts.candidate_envelopes(project_id, candidate.snapshot, (artifact_type,), now=now, reuse=True)[artifact_type]


def mint_alternative(project_id: str, actor_id: str, request_key: str) -> str:
    """§4: as D109 mints a proposal's ID from its request key (D041)."""
    from homedesign.model.commands import mint

    return mint("alternative", project_id, actor_id, request_key, None)


__all__ = ["AlternativeService", "Candidate", "StoreAlternativeSource", "derive_status", "ready_made_offers"]
