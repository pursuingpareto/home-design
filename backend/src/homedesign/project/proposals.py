"""Proposal records, the step source, and the proposal service (D093, D099, D109–D112; API-002).

``ApplyProposal`` reads a proposal's steps through a ``ProposalSource`` inside the same transaction as
the head (preview) or the locked project row (commit), as it loads an undo target (MODEL-007 §4, §9).
The application configures ``StoreProposalSource`` over the store's append-only proposal records.

``ProposalService`` turns a request in words into a stored record: it reads the head and the thread,
calls ``homedesign.ai.decide`` outside any transaction (the engine may take up to 60 s, D095), and
stores the outcome in a second short transaction (API-002 §6.2). A record's status is derived on
read from its outcome, its event, and the project's head (§5.1); it is never stored.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol

from homedesign.model import codes
from homedesign.model.canonical import fingerprint
from homedesign.model.codes import Stage
from homedesign.model.commands import ProposalInput, mint, propose
from homedesign.model.commands.envelope import reject
from homedesign.model.commands.proposal import AI_GENERATED_WARNING
from homedesign.model.commands.propose import WARNINGS
from homedesign.model.paths import is_canonical_uuid, render
from homedesign.model.validation import _Collector

from .errors import AiRateLimited, AiUnavailable, CommandRejected, IdempotencyConflict, NotFound, ProjectError
from .loading import load_snapshot
from .store import ProposalEventRow, ProposalRow
from .timefmt import format_timestamp

if TYPE_CHECKING:
    from .service import ProjectService

log = logging.getLogger("homedesign.project.proposals")

LIST_LIMIT_DEFAULT, LIST_LIMIT_MAX = 50, 100  # API-002 §7.2
VIEW_TYPES = ("plan2d", "mesh3d")  # D094
# vs-03.md item 12 (AC3-07): on every record, whatever its outcome.
RECORD_WARNINGS = (*WARNINGS, AI_GENERATED_WARNING)


class ProposalSource(Protocol):
    def get(self, tx: Any, project_id: str, proposal_id: str) -> ProposalInput | None:
        """The proposal ``proposal_id`` of project ``project_id`` as of ``tx``, or ``None``.

        ``is_open`` is true when the record's outcome is ``proposal`` and no ``applied``,
        ``rejected``, follow-up ``superseded``, or ``kept`` event exists (D093, ALT-001 §5.4). Another project's proposal
        is ``None``, like a missing one (D050).

        A source whose records are the store's own sets ``records_in_store = True``; only then do
        commits name the proposal in ``operations.proposal_id`` and append its ``applied`` event.
        """
        ...


class StoreProposalSource:
    """The application's source: the store's proposal records and events, read through ``tx`` (D099)."""

    records_in_store = True

    def get(self, tx: Any, project_id: str, proposal_id: str) -> ProposalInput | None:
        row = tx.get_proposal(project_id, proposal_id)
        if row is None:
            return None
        is_open = row.outcome == "proposal" and tx.get_proposal_event(proposal_id) is None
        return ProposalInput(row.proposal_id, row.project_id, row.base_revision_id, is_open, list(row.steps))


class MemoryProposalSource:
    """An in-memory source for tests. It ignores ``tx``: its records are not part of any store."""

    def __init__(self) -> None:
        self._records: dict[str, ProposalInput] = {}

    def add(self, proposal_id: str, project_id: str, base_revision_id: str, steps: Sequence[Any], *, is_open: bool = True) -> ProposalInput:
        record = ProposalInput(proposal_id, project_id, base_revision_id, is_open, list(steps))
        self._records[proposal_id] = record
        return record

    def close(self, proposal_id: str) -> None:
        """Mark the proposal applied, rejected, or superseded (D093)."""
        record = self._records[proposal_id]
        self._records[proposal_id] = ProposalInput(record.proposal_id, record.project_id, record.base_revision_id, False, record.steps)

    def get(self, tx: Any, project_id: str, proposal_id: str) -> ProposalInput | None:
        record = self._records.get(proposal_id)
        return record if record is not None and record.project_id == project_id else None


# --- status (§5.1) ---------------------------------------------------------------------------------


def derive_status(row: ProposalRow, event: ProposalEventRow | None, head_revision_id: str) -> dict[str, Any]:
    """``status``, ``superseded_reason``, ``superseded_by``, ``revision_id``, and ``closed_at``, derived on read."""
    status: dict[str, Any] = {"status": None, "superseded_reason": None, "superseded_by": None, "revision_id": None, "alternative_id": None,
                              "closed_at": format_timestamp(event.created_at) if event else None}
    if row.outcome != "proposal":
        return status
    if event is not None:
        status["status"] = event.kind
        if event.kind == "applied":
            status["revision_id"] = event.revision_id
        elif event.kind == "superseded":
            status |= {"superseded_reason": "follow_up", "superseded_by": event.superseded_by}
        elif event.kind == "kept":  # ALT-001 §5.4 (D140): kept as an alternative
            status["alternative_id"] = event.alternative_id
    elif row.base_revision_id != head_revision_id:  # the head only moves forward, so this never reverts
        status |= {"status": "superseded", "superseded_reason": "head_moved"}
    else:
        status["status"] = "open"
    return status


def _engine(row: ProposalRow) -> dict[str, str]:
    return {"engine": row.engine, "version": row.engine_version}


def record_body(row: ProposalRow, event: ProposalEventRow | None, head_revision_id: str) -> dict[str, Any]:
    """The record as the routes return it (§7.1). ``steps`` and ``attempts`` are the stored JSON values."""
    status = derive_status(row, event, head_revision_id)
    return {
        "proposal_id": row.proposal_id,
        "project_id": row.project_id,
        "actor_id": row.actor_id,
        "request_key": row.request_key,
        "base_revision_id": row.base_revision_id,
        "request_text": row.request_text,
        "thread_id": row.thread_id,
        "follows_proposal_id": row.follows_proposal_id,
        "thread_position": row.thread_position,
        "outcome": row.outcome,
        "explanation": row.explanation,
        "steps": row.steps,
        "unsupported": row.unsupported,
        "no_change_reason": row.no_change_reason,
        "attempts": row.attempts,
        "engine": _engine(row),
        "context_format": row.context_format,
        **{k: status[k] for k in ("status", "superseded_reason", "superseded_by", "revision_id", "alternative_id", "closed_at")},
        "warnings": [dict(w) for w in RECORD_WARNINGS],
        "requested_at": format_timestamp(row.requested_at),
        "created_at": format_timestamp(row.created_at),
    }


def summary_body(row: ProposalRow, event: ProposalEventRow | None, head_revision_id: str) -> dict[str, Any]:
    """A list entry (§7.2): no steps, explanation, or attempts."""
    status = derive_status(row, event, head_revision_id)
    return {
        "proposal_id": row.proposal_id,
        "thread_id": row.thread_id,
        "follows_proposal_id": row.follows_proposal_id,
        "thread_position": row.thread_position,
        "request_text": row.request_text,
        "outcome": row.outcome,
        "status": status["status"],
        "superseded_reason": status["superseded_reason"],
        "superseded_by": status["superseded_by"],
        "revision_id": status["revision_id"],
        "alternative_id": status["alternative_id"],
        "step_count": len(row.steps),
        "engine": _engine(row),
        "base_revision_id": row.base_revision_id,
        "created_at": format_timestamp(row.created_at),
        "closed_at": status["closed_at"],
    }


# --- request bodies --------------------------------------------------------------------------------


@dataclass(frozen=True)
class CreateRequest:
    request_key: str
    request_text: str
    follows_proposal_id: str | None

    def canonical(self) -> dict[str, Any]:
        """What ``request_hash`` covers: an absent ``follows_proposal_id`` hashes as null (D109)."""
        return {"request_key": self.request_key, "request_text": self.request_text, "follows_proposal_id": self.follows_proposal_id}


def parse_create(body: Any) -> CreateRequest:
    """`{request_key, request_text, follows_proposal_id?}`, strictly (API-001 §5; API-002 §6.1). Stage 1."""
    out = _Collector()
    if not isinstance(body, dict):
        out.add("", codes.WRONG_TYPE, "The body must be an object.")
    else:
        for key in body:
            if key not in ("request_key", "request_text", "follows_proposal_id"):
                out.add(render([key]), codes.UNKNOWN_FIELD, "Unknown field.")
        key = body.get("request_key")
        if "request_key" not in body:
            out.add("request_key", codes.MISSING_FIELD, "Field is required.")
        elif not isinstance(key, str):
            out.add("request_key", codes.WRONG_TYPE, "Expected a string.", key)
        elif not is_canonical_uuid(key):
            out.add("request_key", codes.INVALID_UUID, "Expected a canonical UUID.", key)
        text = body.get("request_text")
        if "request_text" not in body:
            out.add("request_text", codes.MISSING_FIELD, "Field is required.")
        elif not isinstance(text, str):
            out.add("request_text", codes.WRONG_TYPE, "Expected a string.", text)
        elif not text.strip():
            out.add("request_text", codes.EMPTY_TEXT, "The request has no text.")
        follows = body.get("follows_proposal_id")
        if follows is not None and not isinstance(follows, str):
            out.add("follows_proposal_id", codes.WRONG_TYPE, "Expected a string or null.", follows)
        elif follows is not None and not is_canonical_uuid(follows):
            out.add("follows_proposal_id", codes.INVALID_UUID, "Expected a canonical UUID.", follows)
    if (result := out.result(Stage.SYNTACTIC)) is not None:
        raise CommandRejected(result)
    return CreateRequest(body["request_key"], body["request_text"], body.get("follows_proposal_id"))


def parse_empty(body: Any) -> None:
    """The reject body: `{}` (§7.3)."""
    out = _Collector()
    if not isinstance(body, dict):
        out.add("", codes.WRONG_TYPE, "The body must be an object.")
    else:
        for key in body:
            out.add(render([key]), codes.UNKNOWN_FIELD, "Unknown field.")
    if (result := out.result(Stage.SYNTACTIC)) is not None:
        raise CommandRejected(result)


def _rejected(path: str, code: str, message: str, value: Any = None) -> CommandRejected:
    return CommandRejected(reject(path, code, message, value))


def _project(tx, project_id: str, *, lock: bool):
    row = tx.get_project(project_id, lock=lock) if is_canonical_uuid(project_id) else None
    if row is None:
        raise NotFound("Project not found.")
    return row


def _found(tx, project_id: str, proposal_id: str) -> ProposalRow:
    row = tx.get_proposal(project_id, proposal_id) if is_canonical_uuid(proposal_id) else None
    if row is None:
        raise NotFound("Proposal not found.")
    return row


# --- the service ------------------------------------------------------------------------------------


class ProposalService:
    """Create, list, read, reject, and inspect proposals (API-002 §6–§8). Callers authorize first (D050).

    ``engine`` is ``None`` when the AI is off: only ``create`` needs it (D111). ``limiter`` is the
    application's one ``RequestLimiter`` (D104). ``monotonic`` is the clock of ``decide``'s deadline.
    """

    def __init__(self, projects: ProjectService, *, engine: Any, limiter: Any, monotonic: Callable[[], float] = time.monotonic) -> None:
        self.projects = projects
        self.store = projects.store
        self.engine = engine
        self.limiter = limiter
        self.monotonic = monotonic

    # --- create (§6) ---

    def create(self, project_id: str, body: Any, *, actor_id: str, clock: Callable[[], datetime]) -> tuple[int, dict[str, Any]]:
        """``(201, record)`` for a new record, ``(200, record + replayed)`` for a retry (D109)."""
        from homedesign.ai.context import CONTEXT_FORMAT
        from homedesign.ai.decide import decide
        from homedesign.ai.engine import EngineUnavailable, RequestLimited, RequestTooLarge, ThreadEntry

        request = parse_create(body)
        requested_at = clock()
        proposal_id = mint("proposal", project_id, actor_id, request.request_key, None)  # D041, D109
        request_hash = fingerprint(request.canonical())

        # 1. Read: idempotency, the head, and the thread (one transaction, no lock).
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=False)
            existing = tx.find_proposal_by_key(project_id, actor_id, request.request_key)
            if existing is not None:
                return self._replay(tx, existing, request_hash, project.head_revision_id)
            head = load_snapshot(tx, project_id, project.head_revision_id)
            thread = self._thread(tx, project_id, request.follows_proposal_id)

        # 2. Decide, outside any transaction. Nothing is stored for a refused request (D095, D112).
        entries = [ThreadEntry(r.request_text, r.outcome, r.explanation, r.steps, r.unsupported, r.no_change_reason) for r in thread]
        started = time.perf_counter()
        try:
            outcome = decide(
                head, request.request_text, entries, engine=self.engine, actor_id=actor_id, at=format_timestamp(requested_at),
                check_id=mint("proposal-check", project_id, actor_id, proposal_id, None), limiter=self.limiter, clock=self.monotonic,
            )
        except EngineUnavailable as exc:
            cause = type(exc.__cause__).__name__ if exc.__cause__ is not None else None
            log.warning("proposal request unavailable: project=%s error=%s cause=%s duration_ms=%.0f", project_id, type(exc).__name__, cause,
                        (time.perf_counter() - started) * 1000)
            raise AiUnavailable() from None
        except RequestLimited as exc:
            log.info("proposal request limited: project=%s retry_after_s=%d", project_id, exc.retry_after_s)
            raise AiRateLimited(exc.retry_after_s) from None
        except RequestTooLarge as exc:
            log.info("proposal request too large: project=%s field=%s value=%d", project_id, exc.field, exc.value)
            path = "request_text" if exc.field == "request_text" else "follows_proposal_id"
            raise _rejected(path, codes.PAYLOAD_LIMIT_EXCEEDED, str(exc), exc.value) from None
        duration_ms = (time.perf_counter() - started) * 1000

        # 3. Store (one transaction, project row locked, as commits and rejects take it).
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=True)
            existing = tx.find_proposal_by_key(project_id, actor_id, request.request_key)
            if existing is not None:  # a concurrent request with this key stored first
                return self._replay(tx, existing, request_hash, project.head_revision_id)
            thread = self._thread(tx, project_id, request.follows_proposal_id)  # a concurrent follow-up may have taken the position
            followed = thread[-1] if thread else None
            row = ProposalRow(
                proposal_id=proposal_id,
                project_id=project_id,
                actor_id=actor_id,
                request_key=request.request_key,
                request_hash=request_hash,
                base_revision_id=head.revision_id,
                request_text=request.request_text,
                thread_id=followed.thread_id if followed else proposal_id,
                follows_proposal_id=followed.proposal_id if followed else None,
                thread_position=followed.thread_position + 1 if followed else 1,
                engine=outcome.engine.engine,
                engine_version=outcome.engine.version,
                context_format=CONTEXT_FORMAT,
                outcome=outcome.outcome,
                explanation=outcome.explanation,
                steps=list(outcome.steps),
                unsupported=outcome.unsupported,
                no_change_reason=outcome.no_change_reason,
                attempts=[dict(a) for a in outcome.attempts],
                requested_at=requested_at,
                created_at=clock(),
            )
            tx.insert_proposal(row)
            # D110: a follow-up supersedes the proposal it follows only if that one has no event yet.
            if followed is not None and followed.outcome == "proposal" and tx.get_proposal_event(followed.proposal_id) is None:
                tx.insert_proposal_event(ProposalEventRow(str(uuid.uuid4()), followed.proposal_id, project_id, "superseded", actor_id, None, None,
                                                          proposal_id, row.created_at))
            stored = tx.get_proposal(project_id, proposal_id)
            body_out = record_body(stored, None, project.head_revision_id)
        log.info("proposal created: project=%s proposal=%s outcome=%s engine=%s version=%s steps=%d attempts=%d duration_ms=%.0f",
                 project_id, proposal_id, outcome.outcome, outcome.engine.engine, outcome.engine.version, len(outcome.steps),
                 len(outcome.attempts), duration_ms)
        return 201, body_out

    def _replay(self, tx, existing: ProposalRow, request_hash: str, head_revision_id: str) -> tuple[int, dict[str, Any]]:
        if existing.request_hash != request_hash:
            raise IdempotencyConflict("request_key was already used for a different request.")
        log.info("proposal replayed: project=%s proposal=%s", existing.project_id, existing.proposal_id)
        return 200, record_body(existing, tx.get_proposal_event(existing.proposal_id), head_revision_id) | {"replayed": True}

    @staticmethod
    def _thread(tx, project_id: str, follows_proposal_id: str | None) -> list[ProposalRow]:
        """The thread up to and including the followed proposal, oldest first (D110: it must be the latest)."""
        if follows_proposal_id is None:
            return []
        followed = tx.get_proposal(project_id, follows_proposal_id)
        if followed is None:
            raise _rejected("follows_proposal_id", codes.DANGLING_REFERENCE, "No such proposal in this project.", follows_proposal_id)
        thread = tx.get_thread(followed.thread_id)
        if thread[-1].proposal_id != followed.proposal_id:
            raise _rejected("follows_proposal_id", codes.PROPOSAL_NOT_LATEST, "A follow-up names the latest proposal of its thread.",
                            follows_proposal_id)
        return thread

    # --- read, list (§7.1, §7.2) ---

    def get(self, project_id: str, proposal_id: str) -> dict[str, Any]:
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=False)
            row = _found(tx, project_id, proposal_id)
            return record_body(row, tx.get_proposal_event(proposal_id), project.head_revision_id)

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
        if (result := out.result(Stage.SYNTACTIC)) is not None:
            raise CommandRejected(result)
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=False)
            position = None
            if before is not None:
                cursor = tx.get_proposal(project_id, before)
                if cursor is None:
                    raise _rejected("before", codes.DANGLING_REFERENCE, "No such proposal in this project.", before)
                position = cursor.log_position
            if not 1 <= count <= LIST_LIMIT_MAX:
                raise _rejected("limit", codes.OUT_OF_RANGE, f"limit is 1 to {LIST_LIMIT_MAX}.", count)
            rows = tx.list_proposals(project_id, count + 1, position)
        page = rows[:count]
        return {
            "proposals": [summary_body(row, event, project.head_revision_id) for row, event in page],
            "next_before": page[-1][0].proposal_id if len(rows) > count else None,
        }

    # --- reject (§7.3) ---

    def reject(self, project_id: str, proposal_id: str, body: Any, *, actor_id: str, now: datetime) -> dict[str, Any]:
        parse_empty(body)
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=True)  # serializes with commits (ApplyProposal) and follow-ups
            row = _found(tx, project_id, proposal_id)
            event = tx.get_proposal_event(proposal_id)
            status = derive_status(row, event, project.head_revision_id)["status"]
            if status == "open":
                event = ProposalEventRow(str(uuid.uuid4()), proposal_id, project_id, "rejected", actor_id, None, None, None, now)
                tx.insert_proposal_event(event)
            elif status != "rejected":  # a repeated reject is harmless
                raise _rejected("", codes.PROPOSAL_NOT_OPEN, "Only an open proposal can be rejected.", status or row.outcome)
            return record_body(row, event, project.head_revision_id)

    # --- candidate views (§8, D094) ---

    def views(self, project_id: str, proposal_id: str, command_id: str | None, *, actor_id: str, now: datetime) -> dict[str, Any]:
        """``plan2d`` and ``mesh3d`` of the candidate the commit with ``command_id`` would create. Writes nothing."""
        if command_id is None:
            raise _rejected("command_id", codes.MISSING_FIELD, "command_id is required: the command_id of the ApplyProposal preview.")
        if not is_canonical_uuid(command_id):
            raise _rejected("command_id", codes.INVALID_UUID, "Expected a canonical UUID.", command_id)
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            row = _found(tx, project_id, proposal_id)
            if row.outcome != "proposal":
                raise NotFound("This proposal has no candidate.")
            base = load_snapshot(tx, project_id, row.base_revision_id)
        command = {"command_id": command_id, "project_id": project_id, "base_revision_id": row.base_revision_id,
                   "type": "ApplyProposal", "args": {"proposal_id": proposal_id}}
        # Open whatever its status: views are derived on the base, so any proposal can be inspected.
        proposal = ProposalInput(proposal_id, project_id, row.base_revision_id, True, list(row.steps))
        proposed = propose(base, command, actor_id=actor_id, at=format_timestamp(now), proposal=proposal)
        if not proposed.accepted:  # records and revisions are immutable, and run_steps accepted these steps on this base
            raise ProjectError("A stored proposal no longer applies on its base.")
        candidate = proposed.change.candidate
        envelopes = self.projects.artifacts.candidate_envelopes(project_id, candidate, VIEW_TYPES, now=now)
        return {"proposal_id": proposal_id, "base_revision_id": row.base_revision_id, "revision_id": candidate.revision_id, **envelopes}
