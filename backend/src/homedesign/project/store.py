"""Revision store interface and an in-memory implementation (MODEL-004 §3).

Both implementations must pass the same contract tests. Rows are plain value objects;
snapshots are stored as JSON values (``Snapshot.model_dump(mode="json")``).
"""

from __future__ import annotations

import copy
import dataclasses
import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Protocol


@dataclass(frozen=True)
class ProjectRow:
    project_id: str
    head_revision_id: str
    head_sequence: int
    created_at: datetime
    created_by: str


@dataclass(frozen=True)
class RevisionRow:
    revision_id: str
    project_id: str
    parent_revision_id: str | None
    sequence: int
    model_schema_version: int
    snapshot: dict[str, Any]
    fingerprint: str
    created_at: datetime


@dataclass(frozen=True)
class OperationRow:
    operation_id: str
    project_id: str | None
    actor_id: str
    command_id: str | None
    command_type: str | None
    command: Any
    command_hash: str | None
    base_revision_id: str | None
    result: str  # committed | noop | rejected
    rejection_code: str | None
    revision_id: str | None
    classification: str | None
    classification_version: str | None
    created_at: datetime
    # API-002 §4.3: the stored proposal of an ApplyProposal attempt, when the step source found it.
    proposal_id: str | None = None
    # ALT-001 §4: the stored alternative of an ApplyAlternative attempt, when the step source found it.
    alternative_id: str | None = None


@dataclass(frozen=True)
class ProposalRow:
    """A proposal record (API-002 §4.1; D093). Append-only; its status is derived on read (§5.1)."""

    proposal_id: str
    project_id: str
    actor_id: str
    request_key: str
    request_hash: str
    base_revision_id: str
    request_text: str
    thread_id: str
    follows_proposal_id: str | None
    thread_position: int
    engine: str
    engine_version: str
    context_format: str
    outcome: str  # proposal | no_change | invalid
    explanation: str
    steps: list
    unsupported: str | None
    no_change_reason: str | None
    attempts: list
    requested_at: datetime
    created_at: datetime
    log_position: int = 0  # assigned by the store on insert; append order


@dataclass(frozen=True)
class ProposalEventRow:
    """The one event that closes a proposal (API-002 §4.2): applied, rejected, or superseded."""

    event_id: str
    proposal_id: str
    project_id: str
    kind: str  # applied | rejected | superseded | kept (ALT-001 §5.4)
    actor_id: str
    revision_id: str | None  # applied only
    operation_id: str | None  # applied only
    superseded_by: str | None  # superseded only
    created_at: datetime
    alternative_id: str | None = None  # kept only: the alternative that holds the proposal's steps


@dataclass(frozen=True)
class AlternativeRow:
    """An alternative (ALT-001 §4; D138): a change set on a base revision, outside the model. Append-only."""

    alternative_id: str
    project_id: str
    actor_id: str
    request_key: str
    request_hash: str
    label: str
    base_revision_id: str
    origin: str  # user | proposal | ready_made | recreated
    proposal_id: str | None  # origin proposal
    ready_made: str | None  # origin ready_made: other_wall_assembly | engineered_connections | traditional_connections
    recreated_from: str | None  # origin recreated
    recreated_from_version: int | None
    created_at: datetime
    log_position: int = 0  # assigned by the store on insert; append order


@dataclass(frozen=True)
class AlternativeVersionRow:
    """One version of an alternative's steps (§4): stored steps, step references unresolved, 0 to 20."""

    alternative_id: str
    version: int
    steps: list
    change: str  # created | appended | removed_last
    request_key: str | None  # the append's or removal's key; None for version 1
    request_hash: str | None
    actor_id: str
    created_at: datetime


@dataclass(frozen=True)
class AlternativeEventRow:
    """The one event that closes an alternative (§4): chosen or discarded."""

    event_id: str
    alternative_id: str
    project_id: str
    kind: str  # chosen | discarded
    actor_id: str
    version: int | None  # chosen only
    revision_id: str | None  # chosen only
    operation_id: str | None  # chosen only
    created_at: datetime


@dataclass(frozen=True)
class ArtifactRow:
    """A derived artifact (ART-001 §5). Recomputable; not part of the audit trail."""

    project_id: str
    revision_id: str
    artifact_type: str
    input_fingerprint: str
    generator_id: str
    generator_version: str
    status: str  # CURRENT | UNAVAILABLE | FAILED
    payload: Any
    error: Any
    warnings: list
    generated_at: datetime


@dataclass(frozen=True)
class SiteRow:
    """A project's private site (SITE-001 §5; D131). Replaceable and deletable; outside the audit trail."""

    project_id: str
    latitude: float = dataclasses.field(repr=False)
    longitude: float = dataclasses.field(repr=False)
    set_by: str
    set_at: datetime
    lookup: dict  # {snow, elevation}, without coordinates (§8.1)


class StoreTx(Protocol):
    def get_project(self, project_id: str, *, lock: bool = False) -> ProjectRow | None: ...
    def list_projects(self, created_by: str) -> list[ProjectRow]: ...  # newest first, then project_id
    def get_revision(self, project_id: str, revision_id: str) -> RevisionRow | None: ...
    def list_revisions(self, project_id: str) -> list[tuple[RevisionRow, OperationRow | None]]: ...
    def find_operation(self, project_id: str, actor_id: str, command_id: str) -> OperationRow | None: ...
    def find_creation(self, actor_id: str, command_id: str) -> OperationRow | None: ...
    def list_operations(self, project_id: str) -> list[OperationRow]: ...  # append order
    def insert_project(self, row: ProjectRow) -> None: ...
    def insert_revision(self, row: RevisionRow) -> None: ...
    def insert_operation(self, row: OperationRow) -> None: ...
    def set_head(self, project_id: str, revision_id: str, sequence: int) -> None: ...
    def get_artifacts(self, revision_id: str, artifact_type: str) -> list[ArtifactRow]: ...
    def put_artifact(self, row: ArtifactRow) -> None: ...  # keeps an existing row with the same key
    # DEP-001 §7: a CURRENT or UNAVAILABLE row of this project, of any revision, with this type, fingerprint,
    # and generator version; the earliest by generated_at, then revision_id. Never another project's row.
    def find_reusable_artifact(self, project_id: str, artifact_type: str, input_fingerprint: str, generator_version: str) -> ArtifactRow | None: ...
    def delete_artifacts(self, revision_id: str) -> None: ...  # derived data may be discarded
    def get_price_book(self, project_id: str) -> dict | None: ...  # latest version, or None
    def insert_price_book(self, row: dict) -> None: ...  # append-only versions
    def get_carbon_book(self, project_id: str) -> dict | None: ...  # ENV-001 §8 (D167): latest version, or None
    def insert_carbon_book(self, row: dict) -> None: ...  # append-only versions
    # API-002 §4.4: proposal records and events, append-only.
    def insert_proposal(self, row: ProposalRow) -> None: ...  # a taken key or thread position raises DuplicateProposal
    def get_proposal(self, project_id: str, proposal_id: str) -> ProposalRow | None: ...  # another project's is None
    def find_proposal_by_key(self, project_id: str, actor_id: str, request_key: str) -> ProposalRow | None: ...
    def get_thread(self, thread_id: str) -> list[ProposalRow]: ...  # oldest first
    # Newest first; only rows before ``before_position`` when given; each with its event or None.
    def list_proposals(self, project_id: str, limit: int, before_position: int | None) -> list[tuple[ProposalRow, ProposalEventRow | None]]: ...
    def insert_proposal_event(self, row: ProposalEventRow) -> None: ...  # a second event for a proposal raises DuplicateEvent
    def get_proposal_event(self, proposal_id: str) -> ProposalEventRow | None: ...
    # ALT-001 §4: alternatives, their versions and events, append-only; targets, versioned per project.
    def insert_alternative(self, row: AlternativeRow) -> None: ...  # a taken key raises DuplicateAlternative
    def get_alternative(self, project_id: str, alternative_id: str) -> AlternativeRow | None: ...  # another project's is None
    def find_alternative_by_key(self, project_id: str, actor_id: str, request_key: str) -> AlternativeRow | None: ...
    # Newest first; only rows before ``before_position`` when given; each with its latest version and its event or None.
    def list_alternatives(self, project_id: str, limit: int | None = None, before_position: int | None = None
                          ) -> list[tuple[AlternativeRow, AlternativeVersionRow, AlternativeEventRow | None]]: ...
    def insert_alternative_version(self, row: AlternativeVersionRow) -> None: ...  # a taken version or key raises DuplicateAlternative
    def get_alternative_version(self, alternative_id: str, version: int | None = None) -> AlternativeVersionRow | None: ...  # None: latest
    def find_alternative_version_by_key(self, alternative_id: str, request_key: str) -> AlternativeVersionRow | None: ...
    def insert_alternative_event(self, row: AlternativeEventRow) -> None: ...  # a second event raises DuplicateEvent
    def get_alternative_event(self, alternative_id: str) -> AlternativeEventRow | None: ...
    def put_targets(self, row: dict) -> None: ...  # append-only versions
    def get_targets(self, project_id: str) -> dict | None: ...  # latest version, or None
    # SITE-001 §5: one replaceable, deletable row per project.
    def get_site(self, project_id: str) -> SiteRow | None: ...
    def get_site_lookup(self, project_id: str) -> dict | None: ...  # the lookup column only (§8.1)
    def put_site(self, row: SiteRow) -> None: ...  # insert, or replace the project's row
    def delete_site(self, project_id: str) -> bool: ...  # whether a row existed


class RevisionStore(Protocol):
    def transaction(self) -> Any:  # context manager yielding StoreTx; commits on success
        ...


class DuplicateCommand(Exception):
    """A concurrent transaction committed the same idempotency key first."""


class DuplicateProposal(Exception):
    """A proposal with this request key, or at this thread position, is already stored."""


class DuplicateAlternative(Exception):
    """An alternative with this request key, or a version with this number or key, is already stored (ALT-001 §4).
    For a version, PostgreSQL aborts the transaction."""


class DuplicateEvent(Exception):
    """The proposal already has its event (API-002 §4.2). In PostgreSQL the transaction is aborted."""


class UnstorableText(ValueError):
    """The memory store's counterpart of PostgreSQL refusing U+0000 (``text`` and ``jsonb``) or a lone
    surrogate (not UTF-8). An unexpected error: a route reports it as 500 ``INTERNAL`` (API-003 §7)."""


_UNSTORABLE = re.compile(r"[\x00\ud800-\udfff]")
_CONTAINERS = (dict, list, tuple)


def _unstorable(text: str) -> bool:
    # An ASCII string cannot hold a surrogate, and `in` is much faster than a search (API-003 §11 notes).
    return ("\x00" in text) if text.isascii() else _UNSTORABLE.search(text) is not None


def _check_storable(row: Any) -> None:
    """Raise ``UnstorableText`` if a string or key anywhere in ``row`` (a row object, or a dict for a
    price book) holds a character PostgreSQL cannot store. Nothing should reach a store with one after
    the parser-level scan (D113); this keeps the two stores failing alike if something does."""
    if dataclasses.is_dataclass(row) and not isinstance(row, type):
        row = [getattr(row, item.name) for item in dataclasses.fields(row)]
    _walk([row])


def _walk(container: Any) -> None:
    # Numbers are skipped in the loop, without a call each: a snapshot and its artifacts are mostly numbers.
    items = container.items() if type(container) is dict else ((None, child) for child in container)
    for key, child in items:
        if type(key) is str and _unstorable(key):
            raise UnstorableText("A key holds U+0000 or a lone surrogate, which the store cannot hold.")
        kind = type(child)
        if kind is str:
            if _unstorable(child):
                raise UnstorableText("A string holds U+0000 or a lone surrogate, which the store cannot hold.")
        elif kind in _CONTAINERS:
            _walk(child)


# --- in-memory -------------------------------------------------------------------


class _MemoryTx:
    def __init__(self, store: "MemoryStore") -> None:
        self.store = store
        self.projects = dict(store.projects)
        self.revisions = dict(store.revisions)
        self.operations = list(store.operations)
        self.artifacts = dict(store.artifacts)
        self.price_books = dict(store.price_books)
        self.carbon_books = dict(store.carbon_books)
        self.proposals = dict(store.proposals)  # proposal_id -> row, in append order
        self.proposal_events = dict(store.proposal_events)  # proposal_id -> row
        self.sites = dict(store.sites)  # project_id -> row; in the copy, so a rollback drops a write
        self.alternatives = dict(store.alternatives)  # alternative_id -> row, in append order
        self.alternative_versions = dict(store.alternative_versions)  # (alternative_id, version) -> row
        self.alternative_events = dict(store.alternative_events)  # alternative_id -> row
        self.targets = dict(store.targets)  # (project_id, version) -> row

    def get_project(self, project_id, *, lock=False):
        return self.projects.get(project_id)

    def list_projects(self, created_by):
        rows = sorted((p for p in self.projects.values() if p.created_by == created_by), key=lambda p: p.project_id)
        return sorted(rows, key=lambda p: p.created_at, reverse=True)  # stable: ties stay in project_id order

    def get_revision(self, project_id, revision_id):
        row = self.revisions.get(revision_id)
        return copy.deepcopy(row) if row is not None and row.project_id == project_id else None

    def list_revisions(self, project_id):
        rows = sorted((r for r in self.revisions.values() if r.project_id == project_id), key=lambda r: r.sequence)
        by_revision = {o.revision_id: o for o in self.operations if o.result == "committed"}
        return [(copy.deepcopy(r), by_revision.get(r.revision_id)) for r in rows]

    def find_operation(self, project_id, actor_id, command_id):
        return next(
            (o for o in self.operations if o.result in ("committed", "noop") and o.command_type != "CreateReferenceProject"
             and (o.project_id, o.actor_id, o.command_id) == (project_id, actor_id, command_id)),
            None,
        )

    def find_creation(self, actor_id, command_id):
        return next(
            (o for o in self.operations if o.result == "committed" and o.command_type == "CreateReferenceProject"
             and (o.actor_id, o.command_id) == (actor_id, command_id)),
            None,
        )

    def list_operations(self, project_id):
        return [o for o in self.operations if o.project_id == project_id]

    def insert_project(self, row):
        _check_storable(row)
        if row.project_id in self.projects:
            raise ValueError("duplicate project")
        self.projects[row.project_id] = row

    def insert_revision(self, row):
        _check_storable(row)
        if row.revision_id in self.revisions:
            raise ValueError("revisions are append-only")
        if any(r.project_id == row.project_id and r.sequence == row.sequence for r in self.revisions.values()):
            raise ValueError("duplicate sequence")
        self.revisions[row.revision_id] = copy.deepcopy(row)

    def insert_operation(self, row):
        _check_storable(row)
        if any(o.operation_id == row.operation_id for o in self.operations):
            raise ValueError("operations are append-only")
        if row.result in ("committed", "noop") and row.command_type != "CreateReferenceProject":
            if self.find_operation(row.project_id, row.actor_id, row.command_id):
                raise DuplicateCommand()
        if row.result == "committed" and row.command_type == "CreateReferenceProject":
            if self.find_creation(row.actor_id, row.command_id):
                raise DuplicateCommand()
        self.operations.append(copy.deepcopy(row))

    def set_head(self, project_id, revision_id, sequence):
        self.projects[project_id] = replace(self.projects[project_id], head_revision_id=revision_id, head_sequence=sequence)

    def get_artifacts(self, revision_id, artifact_type):
        return [copy.deepcopy(r) for (rev, kind, _), r in self.artifacts.items() if (rev, kind) == (revision_id, artifact_type)]

    def put_artifact(self, row):
        _check_storable(row)
        self.artifacts.setdefault((row.revision_id, row.artifact_type, row.input_fingerprint), copy.deepcopy(row))

    def find_reusable_artifact(self, project_id, artifact_type, input_fingerprint, generator_version):
        matches = [
            r for r in self.artifacts.values()
            if (r.project_id, r.artifact_type, r.input_fingerprint, r.generator_version) == (project_id, artifact_type, input_fingerprint, generator_version)
            and r.status in ("CURRENT", "UNAVAILABLE")
        ]
        return copy.deepcopy(min(matches, key=lambda r: (r.generated_at, r.revision_id))) if matches else None

    def delete_artifacts(self, revision_id):
        self.artifacts = {k: v for k, v in self.artifacts.items() if k[0] != revision_id}

    def get_price_book(self, project_id):
        versions = [v for (pid, _), v in self.price_books.items() if pid == project_id]
        return copy.deepcopy(max(versions, key=lambda r: r["version"])) if versions else None

    def insert_price_book(self, row):
        _check_storable(row)
        key = (row["project_id"], row["version"])
        if key in self.price_books:
            raise ValueError("price books are append-only")
        self.price_books[key] = copy.deepcopy(row)

    def get_carbon_book(self, project_id):
        versions = [v for (pid, _), v in self.carbon_books.items() if pid == project_id]
        return copy.deepcopy(max(versions, key=lambda r: r["version"])) if versions else None

    def insert_carbon_book(self, row):
        _check_storable(row)
        if row["project_id"] not in self.projects:
            raise ValueError("a carbon book belongs to an existing project")  # PostgreSQL: the foreign key
        key = (row["project_id"], row["version"])
        if key in self.carbon_books:
            raise ValueError("carbon books are append-only")
        self.carbon_books[key] = copy.deepcopy(row)

    # --- proposals (API-002 §4) ---

    def insert_proposal(self, row):
        _check_storable(row)
        if row.proposal_id in self.proposals:
            raise DuplicateProposal()
        if self.find_proposal_by_key(row.project_id, row.actor_id, row.request_key) is not None:
            raise DuplicateProposal()
        if any((p.thread_id, p.thread_position) == (row.thread_id, row.thread_position) for p in self.proposals.values()):
            raise DuplicateProposal()
        position = max((p.log_position for p in self.proposals.values()), default=0) + 1
        self.proposals[row.proposal_id] = copy.deepcopy(replace(row, log_position=position))

    def get_proposal(self, project_id, proposal_id):
        row = self.proposals.get(proposal_id)
        return copy.deepcopy(row) if row is not None and row.project_id == project_id else None

    def find_proposal_by_key(self, project_id, actor_id, request_key):
        row = next((p for p in self.proposals.values() if (p.project_id, p.actor_id, p.request_key) == (project_id, actor_id, request_key)), None)
        return copy.deepcopy(row)

    def get_thread(self, thread_id):
        return [copy.deepcopy(p) for p in sorted(self.proposals.values(), key=lambda p: p.thread_position) if p.thread_id == thread_id]

    def list_proposals(self, project_id, limit, before_position):
        rows = [p for p in self.proposals.values() if p.project_id == project_id and (before_position is None or p.log_position < before_position)]
        rows.sort(key=lambda p: p.log_position, reverse=True)
        return [(copy.deepcopy(p), copy.deepcopy(self.proposal_events.get(p.proposal_id))) for p in rows[:limit]]

    def insert_proposal_event(self, row):
        _check_storable(row)
        if row.proposal_id in self.proposal_events:
            raise DuplicateEvent()
        self.proposal_events[row.proposal_id] = copy.deepcopy(row)

    def get_proposal_event(self, proposal_id):
        return copy.deepcopy(self.proposal_events.get(proposal_id))

    # --- alternatives and targets (ALT-001 §4) ---

    def insert_alternative(self, row):
        _check_storable(row)
        if row.alternative_id in self.alternatives or self.find_alternative_by_key(row.project_id, row.actor_id, row.request_key):
            raise DuplicateAlternative()
        if row.project_id not in self.projects or row.base_revision_id not in self.revisions:
            raise ValueError("an alternative belongs to an existing project and revision")  # PostgreSQL: the foreign keys
        position = max((a.log_position for a in self.alternatives.values()), default=0) + 1
        self.alternatives[row.alternative_id] = copy.deepcopy(replace(row, log_position=position))

    def get_alternative(self, project_id, alternative_id):
        row = self.alternatives.get(alternative_id)
        return copy.deepcopy(row) if row is not None and row.project_id == project_id else None

    def find_alternative_by_key(self, project_id, actor_id, request_key):
        row = next((a for a in self.alternatives.values() if (a.project_id, a.actor_id, a.request_key) == (project_id, actor_id, request_key)), None)
        return copy.deepcopy(row)

    def list_alternatives(self, project_id, limit=None, before_position=None):
        rows = [a for a in self.alternatives.values() if a.project_id == project_id and (before_position is None or a.log_position < before_position)]
        rows.sort(key=lambda a: a.log_position, reverse=True)
        if limit is not None:
            rows = rows[:limit]
        return [(copy.deepcopy(a), self.get_alternative_version(a.alternative_id), copy.deepcopy(self.alternative_events.get(a.alternative_id)))
                for a in rows]

    def insert_alternative_version(self, row):
        _check_storable(row)
        if row.alternative_id not in self.alternatives:
            raise ValueError("a version belongs to an existing alternative")  # PostgreSQL: the foreign key
        if (row.alternative_id, row.version) in self.alternative_versions:
            raise DuplicateAlternative()
        if row.request_key is not None and self.find_alternative_version_by_key(row.alternative_id, row.request_key) is not None:
            raise DuplicateAlternative()
        if len(row.steps) > 20:
            raise ValueError("at most 20 steps")  # PostgreSQL: the check
        self.alternative_versions[row.alternative_id, row.version] = copy.deepcopy(row)

    def get_alternative_version(self, alternative_id, version=None):
        versions = [v for (aid, _), v in self.alternative_versions.items() if aid == alternative_id]
        if version is not None:
            versions = [v for v in versions if v.version == version]
        return copy.deepcopy(max(versions, key=lambda v: v.version)) if versions else None

    def find_alternative_version_by_key(self, alternative_id, request_key):
        row = next((v for (aid, _), v in self.alternative_versions.items() if aid == alternative_id and v.request_key == request_key), None)
        return copy.deepcopy(row)

    def insert_alternative_event(self, row):
        _check_storable(row)
        if row.alternative_id in self.alternative_events:
            raise DuplicateEvent()
        self.alternative_events[row.alternative_id] = copy.deepcopy(row)

    def get_alternative_event(self, alternative_id):
        return copy.deepcopy(self.alternative_events.get(alternative_id))

    def put_targets(self, row):
        _check_storable(row)
        if row["project_id"] not in self.projects:
            raise ValueError("targets belong to an existing project")  # PostgreSQL: the foreign key
        key = (row["project_id"], row["version"])
        if key in self.targets:
            raise ValueError("targets are append-only")
        self.targets[key] = copy.deepcopy(row)

    def get_targets(self, project_id):
        versions = [v for (pid, _), v in self.targets.items() if pid == project_id]
        return copy.deepcopy(max(versions, key=lambda r: r["version"])) if versions else None

    # --- the site (SITE-001 §5) ---

    def get_site(self, project_id):
        return copy.deepcopy(self.sites.get(project_id))

    def get_site_lookup(self, project_id):
        row = self.sites.get(project_id)
        return None if row is None else copy.deepcopy(row.lookup)

    def put_site(self, row):
        _check_storable(row)
        if row.project_id not in self.projects:
            raise ValueError("a site belongs to an existing project")  # PostgreSQL: the foreign key
        if not (-90 <= row.latitude <= 90 and -180 <= row.longitude <= 180):
            raise ValueError("coordinates out of range")  # PostgreSQL: the range checks
        self.sites[row.project_id] = copy.deepcopy(row)

    def delete_site(self, project_id):
        return self.sites.pop(project_id, None) is not None


class MemoryStore:
    """Serializable in-memory store: one transaction at a time, applied atomically on success."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.projects: dict[str, ProjectRow] = {}
        self.revisions: dict[str, RevisionRow] = {}
        self.operations: list[OperationRow] = []
        self.artifacts: dict[tuple[str, str, str], ArtifactRow] = {}
        self.price_books: dict[tuple[str, int], dict] = {}
        self.carbon_books: dict[tuple[str, int], dict] = {}
        self.proposals: dict[str, ProposalRow] = {}
        self.proposal_events: dict[str, ProposalEventRow] = {}
        self.sites: dict[str, SiteRow] = {}
        self.alternatives: dict[str, AlternativeRow] = {}
        self.alternative_versions: dict[tuple[str, int], AlternativeVersionRow] = {}
        self.alternative_events: dict[str, AlternativeEventRow] = {}
        self.targets: dict[tuple[str, int], dict] = {}

    @contextmanager
    def transaction(self) -> Iterator[_MemoryTx]:
        with self._lock:
            tx = _MemoryTx(self)
            yield tx
            self.projects, self.revisions, self.operations = tx.projects, tx.revisions, tx.operations
            self.artifacts = tx.artifacts
            self.price_books = tx.price_books
            self.carbon_books = tx.carbon_books
            self.proposals, self.proposal_events = tx.proposals, tx.proposal_events
            self.sites = tx.sites
            self.alternatives, self.alternative_versions, self.alternative_events = tx.alternatives, tx.alternative_versions, tx.alternative_events
            self.targets = tx.targets

    def corrupt_for_test(self, revision_id: str, snapshot: dict[str, Any]) -> None:
        """Test hook: replace a stored snapshot without updating its fingerprint (§8 test 14)."""
        self.revisions[revision_id] = replace(self.revisions[revision_id], snapshot=snapshot)
