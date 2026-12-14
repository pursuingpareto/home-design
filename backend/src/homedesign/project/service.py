"""Project service: create, preview, commit, and reads over a RevisionStore (MODEL-004 §4).

Commit order (D047): idempotency → base revision → command validation → preview token.
Every commit attempt that reaches a project is audited; rejected attempts are recorded in
the same transaction before the error is raised (MODEL-004 §4.5).
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from homedesign.dependencies.registry import ARTIFACT_TYPES  # artifacts.md §1
from homedesign.model.canonical import snapshot_fingerprint
from homedesign.model.commands import AlternativeInput, CandidateChange, ProposalInput, command_hash, parse_command, propose, propose_create
from homedesign.model.paths import is_canonical_uuid
from homedesign.model.schema import Snapshot
from homedesign.model.validation import ValidationResult
from homedesign.site import (
    LookupLimited,
    NoElevationProvider,
    NoSnowProvider,
    SiteInputs,
    SiteLookup,
    SitePoint,
    SlidingWindowLimiter,
    parse_site_body,
)

from . import tokens
from .errors import (
    CommandRejected,
    CorruptRevision,
    IdempotencyConflict,
    NotFound,
    PreviewRequired,
    ProjectError,
    RevisionConflict,
    SiteLookupLimited,
)
from .store import AlternativeEventRow, DuplicateCommand, OperationRow, ProjectRow, ProposalEventRow, RevisionRow, RevisionStore, SiteRow
from .loading import load_snapshot
from .proposals import ProposalSource
from .timefmt import format_timestamp

PREVIEW_TTL = timedelta(minutes=15)  # D047
log = logging.getLogger("homedesign.project")


@dataclass(frozen=True)
class CommitResult:
    """interfaces.md §4 response for a commit or project creation."""

    http_status: int
    project_id: str
    revision_id: str
    parent_revision_id: str | None
    operation_id: str
    sequence: int
    is_noop: bool
    replayed: bool = False
    artifact_statuses: dict[str, str] | None = None  # filled by ART-001; MISSING until derived

    def body(self) -> dict[str, Any]:
        body = {
            "project_id": self.project_id,
            "revision_id": self.revision_id,
            "parent_revision_id": self.parent_revision_id,
            "operation_id": self.operation_id,
            "sequence": self.sequence,
            "is_noop": self.is_noop,
            "artifact_statuses": dict(self.artifact_statuses or {t: "MISSING" for t in ARTIFACT_TYPES}),
        }
        if self.replayed:
            body["replayed"] = True
        return body


@dataclass(frozen=True)
class PreviewResult:
    change: CandidateChange
    preview_token: str
    expires_at: str
    impacted_artifacts: list[str]  # DEP-001 §6, computed here: the model package does not know the derivations
    body: dict[str, Any] = field(repr=False)


@dataclass
class _Failure:
    error: ProjectError


class ProjectService:
    def __init__(
        self,
        store: RevisionStore,
        *,
        token_key: bytes,
        project_id_factory: Callable[[], str] = lambda: str(uuid.uuid4()),
        preview_ttl: timedelta = PREVIEW_TTL,
        registry: Any = None,
        proposals: ProposalSource | None = None,
        site: SiteLookup | None = None,
        alternatives: Any = None,
    ) -> None:
        if not token_key:
            raise ValueError("token_key must be a non-empty secret (D047)")
        from homedesign.dependencies.artifacts import ArtifactService  # lazy: the packages import each other's modules

        self.store = store
        self.artifacts = ArtifactService(store, registry)
        self._key = token_key
        self._new_project_id = project_id_factory
        self._ttl = preview_ttl
        # D099: where ApplyProposal reads a proposal's steps. The application configures the
        # store-backed source (API-002 §5.2); without one, every ApplyProposal names an unknown proposal.
        self.proposals = proposals
        # ALT-001 §7: where ApplyAlternative reads an alternative's steps (``StoreAlternativeSource``, configured by the
        # application); without one, every ApplyAlternative names an unknown alternative.
        self.alternatives = alternatives
        # SITE-001 §7: the site lookup's providers and limit. The application configures them from the
        # environment; without them, both services are `none` (results `not_configured`, no call).
        self.site = site or SiteLookup(NoSnowProvider(), NoElevationProvider(), SlidingWindowLimiter())

    # --- create --------------------------------------------------------------

    def create_project(self, command: Any, *, actor_id: str, now: datetime) -> CommitResult:
        _check_actor(actor_id)
        try:
            with self.store.transaction() as tx:
                outcome = self._create_in(tx, command, actor_id, now)
        except DuplicateCommand:
            # A concurrent identical creation won the race; replay its result.
            return self.create_project(command, actor_id=actor_id, now=now)
        if isinstance(outcome, _Failure):
            raise outcome.error  # the audit row (project_id null) is already committed
        return self._with_artifacts(outcome, now)

    def _create_in(self, tx, command, actor_id, now) -> CommitResult | _Failure:
        def fail(error: ProjectError, parsed: Any = None) -> _Failure:
            tx.insert_operation(_rejected_row(None, actor_id, parsed, None, error.code, now))
            return _Failure(error)

        parsed, error = parse_command(command)
        if error is not None:
            return fail(CommandRejected(error))
        existing = tx.find_creation(actor_id, parsed.command_id)
        if existing is not None:
            if existing.command_hash != command_hash(parsed):
                return fail(IdempotencyConflict("command_id was already used for a different creation command."), parsed)
            return _replayed(tx, existing)
        project_id = self._new_project_id()
        proposed = propose_create(command, project_id=project_id, actor_id=actor_id, at=format_timestamp(now))
        if not proposed.accepted:
            return fail(CommandRejected(proposed.rejection), parsed)
        change = proposed.change
        tx.insert_project(ProjectRow(project_id, change.revision_id, 1, now, actor_id))
        tx.insert_revision(_revision_row(change, project_id, 1, now))
        tx.insert_operation(_operation_row(change, project_id, actor_id, parsed, None, "committed", now))
        return CommitResult(201, project_id, change.revision_id, None, change.operation_id, 1, False)

    # --- preview -------------------------------------------------------------

    def preview(self, project_id: str, command: Any, *, actor_id: str, now: datetime) -> PreviewResult:
        """Run the command against the head without writing anything (interfaces.md §9, test 2)."""
        _check_actor(actor_id)
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=False)
            head = _load(tx, project_id, project.head_revision_id)
            target = _undo_target(tx, project_id, command)
            proposal = self._proposal(tx, project_id, command)
            alternative = self._alternative(tx, project_id, command)
        proposed = propose(head, command, actor_id=actor_id, at=format_timestamp(now), target=target, proposal=proposal, alternative=alternative)
        if not proposed.accepted:
            raise _rejection_error(proposed.rejection)
        change = proposed.change
        expires = now + self._ttl
        token = tokens.issue(
            self._key,
            project_id=project_id,
            actor_id=actor_id,
            base_revision_id=head.revision_id,
            command_hash=change.command_hash,
            expires_at=expires,
        )
        # DEP-001 §6: exactly the artifacts whose fingerprints differ; empty for a no-op.
        impacted = self.artifacts.impact(project_id, head, change.candidate)
        body = change.to_preview_dict() | {"impacted_artifacts": impacted, "preview_token": token, "expires_at": format_timestamp(expires)}
        return PreviewResult(change, token, format_timestamp(expires), impacted, body)

    # --- commit --------------------------------------------------------------

    def commit(
        self,
        project_id: str,
        command: Any,
        preview_token: str | None = None,
        *,
        actor_id: str,
        now: datetime,
    ) -> CommitResult:
        _check_actor(actor_id)
        try:
            with self.store.transaction() as tx:
                outcome = self._commit_in(tx, project_id, command, preview_token, actor_id, now)
        except DuplicateCommand:
            return self.commit(project_id, command, preview_token, actor_id=actor_id, now=now)
        if isinstance(outcome, _Failure):
            raise outcome.error  # the audit row is already committed
        return self._with_artifacts(outcome, now)

    def _with_artifacts(self, result: CommitResult, now: datetime) -> CommitResult:
        """Derive after a new revision (dependencies.md §6); otherwise report current statuses."""
        if result.http_status == 201:
            statuses = self.artifacts.derive_revision(result.project_id, result.revision_id, now=now)
        else:
            statuses = self.artifacts.statuses(result.project_id, result.revision_id)
        return replace(result, artifact_statuses=statuses)

    def _commit_in(self, tx, project_id, command, preview_token, actor_id, now) -> CommitResult | _Failure:
        project = _project(tx, project_id, lock=True)
        proposal: ProposalInput | None = None
        alternative: AlternativeInput | None = None

        def fail(error: ProjectError, parsed: Any = None) -> _Failure:
            tx.insert_operation(_rejected_row(project_id, actor_id, parsed, project.head_revision_id, error.code, now,
                                              self._audited(proposal), self._audited_alternative(alternative)))
            return _Failure(error)

        parsed, error = parse_command(command)
        if error is not None:
            return fail(CommandRejected(error))
        digest = command_hash(parsed)

        # 1. Idempotency.
        existing = tx.find_operation(project_id, actor_id, parsed.command_id)
        if existing is not None:
            if existing.command_hash != digest:
                return fail(IdempotencyConflict("command_id was already used for a different command."), parsed)
            return _replayed(tx, existing)
        # A proposal is read under the row lock and after the idempotency check (MODEL-007 §9.2), so a
        # retry never rereads it, and every later attempt names it in its audit row (API-002 §4.3).
        proposal = self._proposal(tx, project_id, command)
        alternative = self._alternative(tx, project_id, command)  # ALT-001 §7, likewise

        # 2. Base revision.
        base = getattr(parsed, "base_revision_id", None)
        if base is not None and base != project.head_revision_id:
            return fail(RevisionConflict("base_revision_id is not the project head."), parsed)

        # 3. Command validation (deterministic: same IDs and diff as the preview, D041).
        head = _load(tx, project_id, project.head_revision_id)
        proposed = propose(
            head,
            command,
            actor_id=actor_id,
            at=format_timestamp(now),
            target=_undo_target(tx, project_id, command),
            proposal=proposal,
            alternative=alternative,
        )
        if not proposed.accepted:
            return fail(_rejection_error(proposed.rejection), parsed)
        change = proposed.change

        # 4. Preview token (D047).
        try:
            if preview_token is not None:
                tokens.verify(
                    preview_token,
                    self._key,
                    project_id=project_id,
                    actor_id=actor_id,
                    base_revision_id=head.revision_id,
                    command_hash=change.command_hash,
                    now=now,
                )
            elif change.confirmation_required:
                raise PreviewRequired("Consequential commands need a preview token.")
        except ProjectError as exc:
            return fail(exc, parsed)

        audited, chosen = self._audited(proposal), self._audited_alternative(alternative)
        if change.is_noop:  # D045: no revision, and no event (ALT-001 §7: the alternative stays open)
            tx.insert_operation(_operation_row(change, project_id, actor_id, parsed, head.revision_id, "noop", now, audited, chosen))
            return CommitResult(200, project_id, head.revision_id, head.parent_revision_id, change.operation_id, project.head_sequence, True)

        sequence = project.head_sequence + 1
        tx.insert_revision(_revision_row(change, project_id, sequence, now))
        tx.insert_operation(_operation_row(change, project_id, actor_id, parsed, head.revision_id, "committed", now, audited, chosen))
        tx.set_head(project_id, change.revision_id, sequence)
        if audited is not None:
            self._proposal_applied(tx, project_id, audited, change.revision_id, change.operation_id, actor_id, now)
        if chosen is not None:
            self._alternative_chosen(tx, project_id, chosen, parsed.args.version, change.revision_id, change.operation_id, actor_id, now)
        return CommitResult(201, project_id, change.revision_id, head.revision_id, change.operation_id, sequence, False)

    def _proposal(self, tx, project_id: str, command: Any) -> ProposalInput | None:
        """The proposal an ``ApplyProposal`` names, read through the step source (D099)."""
        if self.proposals is None or not (isinstance(command, dict) and command.get("type") == "ApplyProposal" and isinstance(command.get("args"), dict)):
            return None
        proposal_id = command["args"].get("proposal_id")
        if not (isinstance(proposal_id, str) and is_canonical_uuid(proposal_id)):
            return None  # propose reports the argument
        return self.proposals.get(tx, project_id, proposal_id)

    def _alternative(self, tx, project_id: str, command: Any) -> AlternativeInput | None:
        """The alternative an ``ApplyAlternative`` names, read through the step source (ALT-001 §7), with its version's steps."""
        if self.alternatives is None or not (isinstance(command, dict) and command.get("type") == "ApplyAlternative"
                                             and isinstance(command.get("args"), dict)):
            return None
        alternative_id, version = command["args"].get("alternative_id"), command["args"].get("version")
        if not (isinstance(alternative_id, str) and is_canonical_uuid(alternative_id)):
            return None  # propose reports the argument
        if not (type(version) is int and version >= 1):
            version = None  # propose reports the argument; the latest is read
        return self.alternatives.get(tx, project_id, alternative_id, version)

    def _audited_alternative(self, alternative: AlternativeInput | None) -> str | None:
        """The ID ``operations.alternative_id`` names (§4): an alternative found in the store's own records."""
        if alternative is None or not getattr(self.alternatives, "records_in_store", False):
            return None
        return alternative.alternative_id

    def _alternative_chosen(self, tx, project_id: str, alternative_id: str, version: int, revision_id: str, operation_id: str,
                            actor_id: str, now: datetime) -> None:
        """In the commit transaction, after the revision (§7): the ``chosen`` event. A second event raises and rolls back."""
        tx.insert_alternative_event(AlternativeEventRow(str(uuid.uuid4()), alternative_id, project_id, "chosen", actor_id, version, revision_id,
                                                        operation_id, now))

    def _audited(self, proposal: ProposalInput | None) -> str | None:
        """The ID an audit row names (API-002 §4.3): a proposal found in the store's own records.

        A source whose records are not the store's (``MemoryProposalSource`` in tests) has nothing the
        ``operations.proposal_id`` and ``proposal_events`` foreign keys could reference.
        """
        if proposal is None or not getattr(self.proposals, "records_in_store", False):
            return None
        return proposal.proposal_id

    def _proposal_applied(self, tx, project_id: str, proposal_id: str, revision_id: str, operation_id: str, actor_id: str, now: datetime) -> None:
        """Hook in the commit transaction, after the revision is written (MODEL-007 §9.3; API-002 §5.3).

        Appends the proposal's ``applied`` event. A second event for the proposal raises (the unique
        ``proposal_id`` of ``proposal_events``), which rolls back the whole commit.
        """
        tx.insert_proposal_event(ProposalEventRow(str(uuid.uuid4()), proposal_id, project_id, "applied", actor_id, revision_id, operation_id, None, now))

    # --- price books (EST-001 §5; artifacts.md §8.2) ----------------------------

    def set_price_book(self, project_id: str, book: Any, *, actor_id: str, now: datetime) -> dict[str, Any]:
        """Store a new price-book version. Not a model command: creates no revision.

        The head's estimate becomes STALE through its fingerprint and is recomputed on read.
        """
        from homedesign.estimating import validate_price_book

        _check_actor(actor_id)
        validated, error = validate_price_book(book)
        if error is not None:
            raise CommandRejected(error)
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=True)  # serializes concurrent version numbering
            latest = tx.get_price_book(project_id)
            row = {
                "project_id": project_id,
                "version": 1 if latest is None else latest["version"] + 1,
                "price_book_id": str(uuid.uuid4()) if latest is None else latest["price_book_id"],
                "book": validated.model_dump(mode="json"),
                "set_by": actor_id,
                "set_at": now,
            }
            tx.insert_price_book(row)
        return {"price_book_id": row["price_book_id"], "version": row["version"], "set_at": format_timestamp(now)}

    def get_price_book(self, project_id: str) -> dict[str, Any] | None:
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            row = tx.get_price_book(project_id)
        if row is None:
            return None
        return {"price_book_id": row["price_book_id"], "version": row["version"], "book": row["book"],
                "set_by": row["set_by"], "set_at": format_timestamp(row["set_at"])}

    # --- carbon books (ENV-001 §8; D167; artifacts.md §8B) ----------------------------

    def set_carbon_book(self, project_id: str, book: Any, *, actor_id: str, now: datetime) -> dict[str, Any]:
        """Store a new carbon-book version. Not a model command: creates no revision or operation.

        Only the head's `embodied_carbon` becomes STALE, through its fingerprint, and is derived again on read.
        """
        from homedesign.estimating import validate_carbon_book

        _check_actor(actor_id)
        validated, error = validate_carbon_book(book)
        if error is not None:
            raise CommandRejected(error)
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=True)  # serializes concurrent version numbering
            latest = tx.get_carbon_book(project_id)
            row = {
                "project_id": project_id,
                "version": 1 if latest is None else latest["version"] + 1,
                "carbon_book_id": str(uuid.uuid4()) if latest is None else latest["carbon_book_id"],
                "book": validated.model_dump(mode="json"),
                "set_by": actor_id,
                "set_at": now,
            }
            tx.insert_carbon_book(row)
        return {"carbon_book_id": row["carbon_book_id"], "version": row["version"], "set_at": format_timestamp(now)}

    def get_carbon_book(self, project_id: str) -> dict[str, Any] | None:
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            row = tx.get_carbon_book(project_id)
        if row is None:
            return None
        return {"carbon_book_id": row["carbon_book_id"], "version": row["version"], "book": row["book"],
                "set_by": row["set_by"], "set_at": format_timestamp(row["set_at"])}

    # --- the private site (SITE-001 §6, §8; D131, D143, D145) -------------------------------

    def set_site(self, project_id: str, body: Any, *, actor_id: str, now: datetime) -> dict[str, Any]:
        """Store the site and its lookup's results. Not a model command: no revision, operation, or artifact.

        The lookup runs between two transactions, never inside one (§6.1): read the stored site, look up
        (reusing what D143 allows; the limit may refuse it, and then nothing is stored), then store with
        the project row locked. The last request to store wins, also against a concurrent delete.
        """
        _check_actor(actor_id)
        point, error = parse_site_body(body)
        if error is not None:
            raise CommandRejected(error)
        assert point is not None
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            stored = tx.get_site(project_id)
        previous = None if stored is None else (SitePoint(stored.latitude, stored.longitude), SiteInputs.from_lookup(stored.lookup))
        try:
            outcome = self.site.lookup(point, previous, actor_id=actor_id, retrieved_at=format_timestamp(now))
        except LookupLimited as exc:
            log.info("Site lookup limited: project=%s", project_id)
            raise SiteLookupLimited(exc.retry_after_s) from None
        row = SiteRow(project_id, point.latitude, point.longitude, actor_id, now, outcome.inputs.to_lookup())
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=True)
            tx.put_site(row)
        snow, elevation = outcome.inputs.snow, outcome.inputs.elevation
        # §9: status, reason, provider, whether a call was made, and duration; never coordinates or values.
        log.info(
            "Site set: project=%s snow=%s/%s/%s elevation=%s/%s/%s called=%s looked_up=%s duration_ms=%d",
            project_id, snow.status, snow.reason, snow.source.provider, elevation.status, elevation.reason,
            elevation.source.provider, outcome.called, ",".join(outcome.looked_up) or "-", round(outcome.duration_s * 1000),
        )
        return {"site": _site_dict(row), "looked_up": list(outcome.looked_up)}

    def get_site(self, project_id: str) -> dict[str, Any] | None:
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            row = tx.get_site(project_id)
        return None if row is None else _site_dict(row)

    def delete_site(self, project_id: str, *, actor_id: str) -> None:
        """Delete the row and its results; repeated deletes are harmless (§6.3)."""
        _check_actor(actor_id)
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=True)
            existed = tx.delete_site(project_id)
        log.info("Site deleted: project=%s existed=%s", project_id, existed)

    def site_inputs(self, project_id: str) -> SiteInputs | None:
        """The only way an analysis reads the site (§8.1): the stored results, never the coordinates."""
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            lookup = tx.get_site_lookup(project_id)
        return None if lookup is None else SiteInputs.from_lookup(lookup)

    def site_status(self) -> dict[str, Any]:
        return self.site.status()

    # --- authorization (D050) --------------------------------------------------

    def require_owner(self, project_id: str, actor_id: str) -> None:
        """VS-01: only the creator may access a project. Others get NotFound, like a missing project."""
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=False)
        if project.created_by != actor_id:
            raise NotFound("Project not found.")

    # --- reads ---------------------------------------------------------------

    def list_projects(self, actor_id: str) -> list[dict[str, Any]]:
        """The actor's own projects, newest first (UI-001 §8.1; D050: never other actors' projects)."""
        _check_actor(actor_id)
        with self.store.transaction() as tx:
            rows = tx.list_projects(actor_id)
        return [_project_dict(p) for p in rows]

    def get_project(self, project_id: str) -> dict[str, Any]:
        with self.store.transaction() as tx:
            p = _project(tx, project_id, lock=False)
        return _project_dict(p)

    def get_revision(self, project_id: str, revision_id: str) -> Snapshot:
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            return _load(tx, project_id, revision_id)

    def list_revisions(self, project_id: str) -> list[dict[str, Any]]:
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            rows = tx.list_revisions(project_id)
        return [
            {
                "revision_id": r.revision_id,
                "parent_revision_id": r.parent_revision_id,
                "sequence": r.sequence,
                "created_at": format_timestamp(r.created_at),
                "operation_id": op.operation_id if op else None,
                "command_type": op.command_type if op else None,
                "proposal_id": op.proposal_id if op else None,  # API-002 §10.1
                "alternative_id": op.alternative_id if op else None,  # ALT-001 §7 (AC4-12)
            }
            for r, op in rows
        ]

    def list_operations(self, project_id: str) -> list[OperationRow]:
        """The project's audit log, oldest first (used for audit views and replay)."""
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            return tx.list_operations(project_id)


# --- helpers ---------------------------------------------------------------------


def _project_dict(p: ProjectRow) -> dict[str, Any]:
    return {"project_id": p.project_id, "head_revision_id": p.head_revision_id, "head_sequence": p.head_sequence, "created_at": format_timestamp(p.created_at)}


def _site_dict(row: SiteRow) -> dict[str, Any]:
    """§6.2: the coordinates leave the server only in the site routes' responses, to the owner."""
    return {"latitude": row.latitude, "longitude": row.longitude, "set_at": format_timestamp(row.set_at)} | row.lookup


def _check_actor(actor_id: str) -> None:
    if not is_canonical_uuid(actor_id):
        raise ValueError("actor_id must be the authenticated actor's canonical UUID")


def _project(tx, project_id: str, *, lock: bool) -> ProjectRow:
    row = tx.get_project(project_id, lock=lock) if is_canonical_uuid(project_id) else None
    if row is None:
        raise NotFound("Project not found.")
    return row


_load = load_snapshot


def _undo_target(tx, project_id: str, command: Any) -> Snapshot | None:
    if not (isinstance(command, dict) and command.get("type") == "UndoToRevision" and isinstance(command.get("args"), dict)):
        return None
    target_id = command["args"].get("target_revision_id")
    if not (isinstance(target_id, str) and is_canonical_uuid(target_id)):
        return None
    try:
        return _load(tx, project_id, target_id)
    except NotFound:
        return None  # propose reports DANGLING_REFERENCE at args.target_revision_id


def _rejection_error(result: ValidationResult) -> ProjectError:
    if result.code == "REVISION_CONFLICT" and not result.issues:
        return RevisionConflict("base_revision_id is not the project head.")
    return CommandRejected(result)


def _revision_row(change: CandidateChange, project_id: str, sequence: int, now: datetime) -> RevisionRow:
    snapshot = change.candidate
    return RevisionRow(
        revision_id=change.revision_id,
        project_id=project_id,
        parent_revision_id=snapshot.parent_revision_id,
        sequence=sequence,
        model_schema_version=snapshot.model_schema_version,
        snapshot=snapshot.model_dump(mode="json"),
        fingerprint=snapshot_fingerprint(snapshot),
        created_at=now,
    )


def _command_fields(parsed: Any) -> dict[str, Any]:
    if parsed is None:
        return {"command_id": None, "command_type": None, "command": None, "command_hash": None}
    return {
        "command_id": parsed.command_id,
        "command_type": parsed.type,
        "command": parsed.model_dump(mode="json", exclude_unset=True),
        "command_hash": command_hash(parsed),
    }


def _operation_row(change, project_id, actor_id, parsed, base_revision_id, result, now, proposal_id=None, alternative_id=None) -> OperationRow:
    return OperationRow(
        operation_id=change.operation_id,
        project_id=project_id,
        actor_id=actor_id,
        base_revision_id=base_revision_id,
        result=result,
        rejection_code=None,
        revision_id=None if result == "noop" else change.revision_id,
        classification=change.classification,
        classification_version=change.classification_version,
        created_at=now,
        proposal_id=proposal_id,
        alternative_id=alternative_id,
        **_command_fields(parsed),
    )


def _rejected_row(project_id, actor_id, parsed, base_revision_id, code, now, proposal_id=None, alternative_id=None) -> OperationRow:
    # Rejected attempts get a random ID: a later successful retry under the same command_id
    # mints its own deterministic operation ID (D041) and must not collide.
    return OperationRow(
        operation_id=str(uuid.uuid4()),
        project_id=project_id,
        actor_id=actor_id,
        base_revision_id=base_revision_id,
        result="rejected",
        rejection_code=code,
        revision_id=None,
        classification=None,
        classification_version=None,
        created_at=now,
        proposal_id=proposal_id,
        alternative_id=alternative_id,
        **_command_fields(parsed),
    )


def _replayed(tx, op: OperationRow) -> CommitResult:
    """Rebuild the original result from the stored operation (interfaces.md §4: 200, replayed)."""
    if op.result == "noop":
        rev = tx.get_revision(op.project_id, op.base_revision_id)
        return CommitResult(200, op.project_id, rev.revision_id, rev.parent_revision_id, op.operation_id, rev.sequence, True, True)
    rev = tx.get_revision(op.project_id, op.revision_id)
    return CommitResult(200, op.project_id, rev.revision_id, rev.parent_revision_id, op.operation_id, rev.sequence, False, True)
