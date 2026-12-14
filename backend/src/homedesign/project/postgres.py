"""PostgreSQL revision store (MODEL-004 §5): JSONB snapshots, append-only operations, row locks."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .store import (
    AlternativeEventRow,
    AlternativeRow,
    AlternativeVersionRow,
    ArtifactRow,
    DuplicateAlternative,
    DuplicateCommand,
    DuplicateEvent,
    DuplicateProposal,
    OperationRow,
    ProjectRow,
    ProposalEventRow,
    ProposalRow,
    RevisionRow,
    SiteRow,
)

_REVISION_COLUMNS = "revision_id, project_id, parent_revision_id, sequence, model_schema_version, snapshot, fingerprint, created_at"
_OPERATION_COLUMNS = (
    "operation_id, project_id, actor_id, command_id, command_type, command, command_hash, base_revision_id, "
    "result, rejection_code, revision_id, classification, classification_version, created_at, proposal_id, alternative_id"
)
_PROPOSAL_COLUMNS = (
    "proposal_id, project_id, actor_id, request_key, request_hash, base_revision_id, request_text, thread_id, "
    "follows_proposal_id, thread_position, engine, engine_version, context_format, outcome, explanation, steps, "
    "unsupported, no_change_reason, attempts, requested_at, created_at"
)
_EVENT_COLUMNS = "event_id, proposal_id, project_id, kind, actor_id, revision_id, operation_id, superseded_by, created_at, alternative_id"
_ALTERNATIVE_COLUMNS = (
    "alternative_id, project_id, actor_id, request_key, request_hash, label, base_revision_id, origin, proposal_id, ready_made, "
    "recreated_from, recreated_from_version, created_at"
)
_VERSION_COLUMNS = "alternative_id, version, steps, change, request_key, request_hash, actor_id, created_at"
_ALT_EVENT_COLUMNS = "event_id, alternative_id, project_id, kind, actor_id, version, revision_id, operation_id, created_at"


def _s(value: Any) -> Any:
    """UUID columns come back as uuid.UUID; the service works with canonical strings (D030)."""
    return None if value is None else str(value)


def _project(row: dict) -> ProjectRow:
    return ProjectRow(_s(row["project_id"]), _s(row["head_revision_id"]), row["head_sequence"], row["created_at"], _s(row["created_by"]))


def _revision(row: dict) -> RevisionRow:
    return RevisionRow(
        _s(row["revision_id"]), _s(row["project_id"]), _s(row["parent_revision_id"]), row["sequence"],
        row["model_schema_version"], row["snapshot"], row["fingerprint"], row["created_at"],
    )


def _operation(row: dict) -> OperationRow:
    return OperationRow(
        _s(row["operation_id"]), _s(row["project_id"]), _s(row["actor_id"]), _s(row["command_id"]), row["command_type"],
        row["command"], row["command_hash"], _s(row["base_revision_id"]), row["result"], row["rejection_code"],
        _s(row["revision_id"]), row["classification"], row["classification_version"], row["created_at"],
        _s(row["proposal_id"]), _s(row["alternative_id"]),
    )


def _proposal(r: dict) -> ProposalRow:
    return ProposalRow(
        _s(r["proposal_id"]), _s(r["project_id"]), _s(r["actor_id"]), _s(r["request_key"]), r["request_hash"],
        _s(r["base_revision_id"]), r["request_text"], _s(r["thread_id"]), _s(r["follows_proposal_id"]), r["thread_position"],
        r["engine"], r["engine_version"], r["context_format"], r["outcome"], r["explanation"], r["steps"], r["unsupported"],
        r["no_change_reason"], r["attempts"], r["requested_at"], r["created_at"], r["log_position"],
    )


def _event(r: dict) -> ProposalEventRow:
    return ProposalEventRow(
        _s(r["event_id"]), _s(r["proposal_id"]), _s(r["project_id"]), r["kind"], _s(r["actor_id"]), _s(r["revision_id"]),
        _s(r["operation_id"]), _s(r["superseded_by"]), r["created_at"], _s(r["alternative_id"]),
    )


def _alternative(r: dict) -> AlternativeRow:
    return AlternativeRow(
        _s(r["alternative_id"]), _s(r["project_id"]), _s(r["actor_id"]), _s(r["request_key"]), r["request_hash"], r["label"],
        _s(r["base_revision_id"]), r["origin"], _s(r["proposal_id"]), r["ready_made"], _s(r["recreated_from"]),
        r["recreated_from_version"], r["created_at"], r["log_position"],
    )


def _version(r: dict) -> AlternativeVersionRow:
    return AlternativeVersionRow(_s(r["alternative_id"]), r["version"], r["steps"], r["change"], _s(r["request_key"]), r["request_hash"],
                                 _s(r["actor_id"]), r["created_at"])


def _alt_event(r: dict) -> AlternativeEventRow:
    return AlternativeEventRow(_s(r["event_id"]), _s(r["alternative_id"]), _s(r["project_id"]), r["kind"], _s(r["actor_id"]), r["version"],
                               _s(r["revision_id"]), _s(r["operation_id"]), r["created_at"])


def _artifact(r: dict) -> ArtifactRow:
    return ArtifactRow(_s(r["project_id"]), _s(r["revision_id"]), r["artifact_type"], r["input_fingerprint"],
                       r["generator_id"], r["generator_version"], r["status"], r["payload"], r["error"],
                       r["warnings"], r["generated_at"])


class _PostgresTx:
    def __init__(self, conn: psycopg.Connection) -> None:
        self.conn = conn

    def _one(self, sql: str, params: tuple) -> dict | None:
        return self.conn.execute(sql, params).fetchone()

    def get_project(self, project_id, *, lock=False):
        row = self._one(
            "SELECT * FROM projects WHERE project_id = %s" + (" FOR UPDATE" if lock else ""),
            (project_id,),
        )
        return _project(row) if row else None

    def list_projects(self, created_by):
        rows = self.conn.execute(
            "SELECT * FROM projects WHERE created_by = %s ORDER BY created_at DESC, project_id", (created_by,)
        ).fetchall()
        return [_project(r) for r in rows]

    def get_revision(self, project_id, revision_id):
        row = self._one(
            f"SELECT {_REVISION_COLUMNS} FROM revisions WHERE project_id = %s AND revision_id = %s",
            (project_id, revision_id),
        )
        return _revision(row) if row else None

    def list_revisions(self, project_id):
        rows = self.conn.execute(
            f"SELECT {_REVISION_COLUMNS} FROM revisions WHERE project_id = %s ORDER BY sequence", (project_id,)
        ).fetchall()
        ops = {
            _s(o["revision_id"]): _operation(o)
            for o in self.conn.execute(
                f"SELECT {_OPERATION_COLUMNS} FROM operations WHERE project_id = %s AND result = 'committed'", (project_id,)
            ).fetchall()
        }
        return [(_revision(r), ops.get(_s(r["revision_id"]))) for r in rows]

    def find_operation(self, project_id, actor_id, command_id):
        row = self._one(
            f"SELECT {_OPERATION_COLUMNS} FROM operations WHERE project_id = %s AND actor_id = %s AND command_id = %s"
            " AND result IN ('committed', 'noop') AND command_type <> 'CreateReferenceProject'",
            (project_id, actor_id, command_id),
        )
        return _operation(row) if row else None

    def find_creation(self, actor_id, command_id):
        row = self._one(
            f"SELECT {_OPERATION_COLUMNS} FROM operations WHERE actor_id = %s AND command_id = %s"
            " AND result = 'committed' AND command_type = 'CreateReferenceProject'",
            (actor_id, command_id),
        )
        return _operation(row) if row else None

    def list_operations(self, project_id):
        rows = self.conn.execute(
            f"SELECT {_OPERATION_COLUMNS} FROM operations WHERE project_id = %s ORDER BY log_position",
            (project_id,),
        ).fetchall()
        return [_operation(r) for r in rows]

    def insert_project(self, row):
        self.conn.execute(
            "INSERT INTO projects (project_id, head_revision_id, head_sequence, created_at, created_by) VALUES (%s, %s, %s, %s, %s)",
            (row.project_id, row.head_revision_id, row.head_sequence, row.created_at, row.created_by),
        )

    def insert_revision(self, row):
        self.conn.execute(
            f"INSERT INTO revisions ({_REVISION_COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (row.revision_id, row.project_id, row.parent_revision_id, row.sequence, row.model_schema_version,
             Jsonb(row.snapshot), row.fingerprint, row.created_at),
        )

    def insert_operation(self, row):
        try:
            with self.conn.transaction():  # savepoint, so a duplicate does not abort the outer transaction
                self.conn.execute(
                    f"INSERT INTO operations ({_OPERATION_COLUMNS}) VALUES ({', '.join(['%s'] * 16)})",
                    (row.operation_id, row.project_id, row.actor_id, row.command_id, row.command_type,
                     None if row.command is None else Jsonb(row.command), row.command_hash, row.base_revision_id,
                     row.result, row.rejection_code, row.revision_id, row.classification, row.classification_version,
                     row.created_at, row.proposal_id, row.alternative_id),
                )
        except psycopg.errors.UniqueViolation as exc:
            raise DuplicateCommand() from exc

    def set_head(self, project_id, revision_id, sequence):
        self.conn.execute(
            "UPDATE projects SET head_revision_id = %s, head_sequence = %s WHERE project_id = %s",
            (revision_id, sequence, project_id),
        )

    def get_artifacts(self, revision_id, artifact_type):
        rows = self.conn.execute(
            "SELECT * FROM artifacts WHERE revision_id = %s AND artifact_type = %s ORDER BY generated_at, input_fingerprint",
            (revision_id, artifact_type),
        ).fetchall()
        return [_artifact(r) for r in rows]

    def find_reusable_artifact(self, project_id, artifact_type, input_fingerprint, generator_version):
        row = self._one(  # artifacts_reuse_idx (migration 0005)
            "SELECT * FROM artifacts WHERE project_id = %s AND artifact_type = %s AND input_fingerprint = %s"
            " AND generator_version = %s AND status IN ('CURRENT', 'UNAVAILABLE')"
            " ORDER BY generated_at, revision_id LIMIT 1",
            (project_id, artifact_type, input_fingerprint, generator_version),
        )
        return _artifact(row) if row else None

    def put_artifact(self, row):
        self.conn.execute(
            "INSERT INTO artifacts (project_id, revision_id, artifact_type, input_fingerprint, generator_id,"
            " generator_version, status, payload, error, warnings, generated_at)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
            " ON CONFLICT (revision_id, artifact_type, input_fingerprint) DO NOTHING",
            (row.project_id, row.revision_id, row.artifact_type, row.input_fingerprint, row.generator_id,
             row.generator_version, row.status, None if row.payload is None else Jsonb(row.payload),
             None if row.error is None else Jsonb(row.error), Jsonb(row.warnings), row.generated_at),
        )

    def delete_artifacts(self, revision_id):
        self.conn.execute("DELETE FROM artifacts WHERE revision_id = %s", (revision_id,))

    def get_price_book(self, project_id):
        row = self._one("SELECT * FROM price_books WHERE project_id = %s ORDER BY version DESC LIMIT 1", (project_id,))
        if row is None:
            return None
        return {"project_id": _s(row["project_id"]), "version": row["version"], "price_book_id": _s(row["price_book_id"]),
                "book": row["book"], "set_by": _s(row["set_by"]), "set_at": row["set_at"]}

    def insert_price_book(self, row):
        self.conn.execute(
            "INSERT INTO price_books (project_id, version, price_book_id, book, set_by, set_at) VALUES (%s, %s, %s, %s, %s, %s)",
            (row["project_id"], row["version"], row["price_book_id"], Jsonb(row["book"]), row["set_by"], row["set_at"]),
        )

    def get_carbon_book(self, project_id):
        row = self._one("SELECT * FROM carbon_books WHERE project_id = %s ORDER BY version DESC LIMIT 1", (project_id,))
        if row is None:
            return None
        return {"project_id": _s(row["project_id"]), "version": row["version"], "carbon_book_id": _s(row["carbon_book_id"]),
                "book": row["book"], "set_by": _s(row["set_by"]), "set_at": row["set_at"]}

    def insert_carbon_book(self, row):
        self.conn.execute(
            "INSERT INTO carbon_books (project_id, version, carbon_book_id, book, set_by, set_at) VALUES (%s, %s, %s, %s, %s, %s)",
            (row["project_id"], row["version"], row["carbon_book_id"], Jsonb(row["book"]), row["set_by"], row["set_at"]),
        )

    # --- proposals (API-002 §4) ---

    def insert_proposal(self, row):
        try:
            with self.conn.transaction():  # savepoint: a taken key or position does not abort the outer transaction
                self.conn.execute(
                    f"INSERT INTO proposals ({_PROPOSAL_COLUMNS}) VALUES ({', '.join(['%s'] * 21)})",
                    (row.proposal_id, row.project_id, row.actor_id, row.request_key, row.request_hash, row.base_revision_id,
                     row.request_text, row.thread_id, row.follows_proposal_id, row.thread_position, row.engine, row.engine_version,
                     row.context_format, row.outcome, row.explanation, Jsonb(row.steps), row.unsupported, row.no_change_reason,
                     Jsonb(row.attempts), row.requested_at, row.created_at),
                )
        except psycopg.errors.UniqueViolation as exc:
            raise DuplicateProposal() from exc

    def get_proposal(self, project_id, proposal_id):
        row = self._one(f"SELECT log_position, {_PROPOSAL_COLUMNS} FROM proposals WHERE project_id = %s AND proposal_id = %s",
                        (project_id, proposal_id))
        return _proposal(row) if row else None

    def find_proposal_by_key(self, project_id, actor_id, request_key):
        row = self._one(
            f"SELECT log_position, {_PROPOSAL_COLUMNS} FROM proposals WHERE project_id = %s AND actor_id = %s AND request_key = %s",
            (project_id, actor_id, request_key),
        )
        return _proposal(row) if row else None

    def get_thread(self, thread_id):
        rows = self.conn.execute(
            f"SELECT log_position, {_PROPOSAL_COLUMNS} FROM proposals WHERE thread_id = %s ORDER BY thread_position", (thread_id,)
        ).fetchall()
        return [_proposal(r) for r in rows]

    def list_proposals(self, project_id, limit, before_position):
        columns = ", ".join(f"p.{c}" for c in ("log_position", *_PROPOSAL_COLUMNS.split(", ")))
        events = ", ".join(f"e.{c} AS e_{c}" for c in _EVENT_COLUMNS.split(", "))
        rows = self.conn.execute(  # proposals_by_project
            f"SELECT {columns}, {events} FROM proposals p LEFT JOIN proposal_events e ON e.proposal_id = p.proposal_id"
            " WHERE p.project_id = %s AND (%s::bigint IS NULL OR p.log_position < %s::bigint)"
            " ORDER BY p.log_position DESC LIMIT %s",
            (project_id, before_position, before_position, limit),
        ).fetchall()
        out = []
        for r in rows:
            event = {c: r[f"e_{c}"] for c in _EVENT_COLUMNS.split(", ")}
            out.append((_proposal(r), _event(event) if event["event_id"] is not None else None))
        return out

    def insert_proposal_event(self, row):
        # No savepoint: a second event aborts the whole transaction (API-002 §5.3, the backstop).
        try:
            self.conn.execute(
                f"INSERT INTO proposal_events ({_EVENT_COLUMNS}) VALUES ({', '.join(['%s'] * 10)})",
                (row.event_id, row.proposal_id, row.project_id, row.kind, row.actor_id, row.revision_id, row.operation_id,
                 row.superseded_by, row.created_at, row.alternative_id),
            )
        except psycopg.errors.UniqueViolation as exc:
            raise DuplicateEvent() from exc

    def get_proposal_event(self, proposal_id):
        row = self._one(f"SELECT {_EVENT_COLUMNS} FROM proposal_events WHERE proposal_id = %s", (proposal_id,))
        return _event(row) if row else None

    # --- alternatives and targets (ALT-001 §4) ---

    def insert_alternative(self, row):
        try:
            with self.conn.transaction():  # savepoint: a taken key does not abort the outer transaction
                self.conn.execute(
                    f"INSERT INTO alternatives ({_ALTERNATIVE_COLUMNS}) VALUES ({', '.join(['%s'] * 13)})",
                    (row.alternative_id, row.project_id, row.actor_id, row.request_key, row.request_hash, row.label, row.base_revision_id,
                     row.origin, row.proposal_id, row.ready_made, row.recreated_from, row.recreated_from_version, row.created_at),
                )
        except psycopg.errors.UniqueViolation as exc:
            raise DuplicateAlternative() from exc

    def get_alternative(self, project_id, alternative_id):
        row = self._one(f"SELECT log_position, {_ALTERNATIVE_COLUMNS} FROM alternatives WHERE project_id = %s AND alternative_id = %s",
                        (project_id, alternative_id))
        return _alternative(row) if row else None

    def find_alternative_by_key(self, project_id, actor_id, request_key):
        row = self._one(
            f"SELECT log_position, {_ALTERNATIVE_COLUMNS} FROM alternatives WHERE project_id = %s AND actor_id = %s AND request_key = %s",
            (project_id, actor_id, request_key),
        )
        return _alternative(row) if row else None

    def list_alternatives(self, project_id, limit=None, before_position=None):
        rows = self.conn.execute(  # alternatives_by_project
            f"SELECT log_position, {_ALTERNATIVE_COLUMNS} FROM alternatives"
            " WHERE project_id = %s AND (%s::bigint IS NULL OR log_position < %s::bigint) ORDER BY log_position DESC LIMIT %s",
            (project_id, before_position, before_position, limit),
        ).fetchall()
        return [(_alternative(r), self.get_alternative_version(_s(r["alternative_id"])), self.get_alternative_event(_s(r["alternative_id"])))
                for r in rows]

    def insert_alternative_version(self, row):
        # No savepoint: a taken version or key aborts the whole transaction (§4).
        try:
            self.conn.execute(
                f"INSERT INTO alternative_versions ({_VERSION_COLUMNS}) VALUES ({', '.join(['%s'] * 8)})",
                (row.alternative_id, row.version, Jsonb(row.steps), row.change, row.request_key, row.request_hash, row.actor_id, row.created_at),
            )
        except psycopg.errors.UniqueViolation as exc:
            raise DuplicateAlternative() from exc

    def get_alternative_version(self, alternative_id, version=None):
        if version is None:
            row = self._one(f"SELECT {_VERSION_COLUMNS} FROM alternative_versions WHERE alternative_id = %s ORDER BY version DESC LIMIT 1",
                            (alternative_id,))
        else:
            row = self._one(f"SELECT {_VERSION_COLUMNS} FROM alternative_versions WHERE alternative_id = %s AND version = %s",
                            (alternative_id, version))
        return _version(row) if row else None

    def find_alternative_version_by_key(self, alternative_id, request_key):
        row = self._one(f"SELECT {_VERSION_COLUMNS} FROM alternative_versions WHERE alternative_id = %s AND request_key = %s",
                        (alternative_id, request_key))
        return _version(row) if row else None

    def insert_alternative_event(self, row):
        # No savepoint: a second event aborts the whole transaction (§7: the commit's backstop).
        try:
            self.conn.execute(
                f"INSERT INTO alternative_events ({_ALT_EVENT_COLUMNS}) VALUES ({', '.join(['%s'] * 9)})",
                (row.event_id, row.alternative_id, row.project_id, row.kind, row.actor_id, row.version, row.revision_id, row.operation_id,
                 row.created_at),
            )
        except psycopg.errors.UniqueViolation as exc:
            raise DuplicateEvent() from exc

    def get_alternative_event(self, alternative_id):
        row = self._one(f"SELECT {_ALT_EVENT_COLUMNS} FROM alternative_events WHERE alternative_id = %s", (alternative_id,))
        return _alt_event(row) if row else None

    def put_targets(self, row):
        self.conn.execute(
            "INSERT INTO targets (project_id, version, targets_id, targets, set_by, set_at) VALUES (%s, %s, %s, %s, %s, %s)",
            (row["project_id"], row["version"], row["targets_id"], Jsonb(row["targets"]), row["set_by"], row["set_at"]),
        )

    def get_targets(self, project_id):
        row = self._one("SELECT * FROM targets WHERE project_id = %s ORDER BY version DESC LIMIT 1", (project_id,))
        if row is None:
            return None
        return {"project_id": _s(row["project_id"]), "version": row["version"], "targets_id": _s(row["targets_id"]),
                "targets": row["targets"], "set_by": _s(row["set_by"]), "set_at": row["set_at"]}

    # --- the site (SITE-001 §5) ---

    def get_site(self, project_id):
        row = self._one("SELECT project_id, latitude, longitude, set_by, set_at, lookup FROM sites WHERE project_id = %s", (project_id,))
        if row is None:
            return None
        return SiteRow(_s(row["project_id"]), row["latitude"], row["longitude"], _s(row["set_by"]), row["set_at"], row["lookup"])

    def get_site_lookup(self, project_id):
        row = self._one("SELECT lookup FROM sites WHERE project_id = %s", (project_id,))
        return None if row is None else row["lookup"]

    def put_site(self, row):
        self.conn.execute(
            "INSERT INTO sites (project_id, latitude, longitude, set_by, set_at, lookup) VALUES (%s, %s, %s, %s, %s, %s)"
            " ON CONFLICT (project_id) DO UPDATE SET latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude,"
            " set_by = EXCLUDED.set_by, set_at = EXCLUDED.set_at, lookup = EXCLUDED.lookup",
            (row.project_id, row.latitude, row.longitude, row.set_by, row.set_at, Jsonb(row.lookup)),
        )

    def delete_site(self, project_id):
        return self.conn.execute("DELETE FROM sites WHERE project_id = %s", (project_id,)).rowcount > 0


class PostgresStore:
    """One connection per transaction; ``conninfo`` is a libpq connection string or URL."""

    def __init__(self, conninfo: str) -> None:
        self.conninfo = conninfo

    @contextmanager
    def transaction(self) -> Iterator[_PostgresTx]:
        with psycopg.connect(self.conninfo, row_factory=dict_row) as conn:
            with conn.transaction():
                yield _PostgresTx(conn)
