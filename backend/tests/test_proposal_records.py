"""API-002 §14 items 1 and 18, and §4.4's store contract: proposal records and events, migration 0006,
and the store-backed step source. Each store test runs against the in-memory and PostgreSQL stores."""

from __future__ import annotations

import uuid
from dataclasses import replace

import psycopg
import pytest

from homedesign.model.commands import ProposalInput
from homedesign.project import MemoryProposalSource, ProjectService, StoreProposalSource
from homedesign.project.store import DuplicateEvent, DuplicateProposal, ProposalEventRow
from proposal_support import insert_event, insert_record
from test_project import ACTOR, ACTOR_B, KEY, T0, create

STEPS = [{"type": "AddSection", "args": {"nominal_label": "10x10", "actual_width_m": 0.2413, "actual_depth_m": 0.2413}}]


def project(store):
    svc = ProjectService(store, token_key=KEY)
    created = create(svc)
    return svc, created.project_id, created.revision_id


# --- §4.4 store contract (both stores) ---------------------------------------------------------------


def test_insert_and_read_a_record(store):
    _, pid, rev = project(store)
    row = insert_record(store, pid, rev, STEPS)
    with store.transaction() as tx:
        assert tx.get_proposal(pid, row.proposal_id) == row
        assert row.log_position >= 1 and row.steps == STEPS and row.attempts == []
        assert tx.find_proposal_by_key(pid, ACTOR, row.request_key) == row
        assert tx.find_proposal_by_key(pid, ACTOR_B, row.request_key) is None
        assert tx.get_thread(row.proposal_id) == [row]
        assert tx.get_proposal_event(row.proposal_id) is None


def test_another_projects_record_is_none(store):
    svc, pid, rev = project(store)
    other = create(svc).project_id
    row = insert_record(store, pid, rev, STEPS)
    with store.transaction() as tx:
        assert tx.get_proposal(other, row.proposal_id) is None
        assert tx.find_proposal_by_key(other, ACTOR, row.request_key) is None
        assert tx.list_proposals(other, 10, None) == []
        assert tx.get_proposal(pid, str(uuid.uuid4())) is None


def test_taken_key_and_thread_position_raise(store):
    _, pid, rev = project(store)
    row = insert_record(store, pid, rev, STEPS)
    with pytest.raises(DuplicateProposal), store.transaction() as tx:
        fresh = str(uuid.uuid4())
        tx.insert_proposal(replace(row, proposal_id=fresh, thread_id=fresh))  # same key
    follow = insert_record(store, pid, rev, STEPS, follows=row)
    with pytest.raises(DuplicateProposal), store.transaction() as tx:  # a second follow-up at position 2
        tx.insert_proposal(replace(follow, proposal_id=str(uuid.uuid4()), request_key=str(uuid.uuid4())))
    with store.transaction() as tx:
        assert [r.proposal_id for r in tx.get_thread(row.proposal_id)] == [row.proposal_id, follow.proposal_id]


def test_threads_oldest_first(store):
    _, pid, rev = project(store)
    rows = [insert_record(store, pid, rev, STEPS)]
    for _ in range(3):
        rows.append(insert_record(store, pid, rev, STEPS, follows=rows[-1]))
    other = insert_record(store, pid, rev, STEPS)
    with store.transaction() as tx:
        assert [r.proposal_id for r in tx.get_thread(rows[0].proposal_id)] == [r.proposal_id for r in rows]
        assert [r.thread_position for r in tx.get_thread(rows[0].proposal_id)] == [1, 2, 3, 4]
        assert tx.get_thread(other.proposal_id) == [other]


def test_list_newest_first_with_events(store):
    _, pid, rev = project(store)
    rows = [insert_record(store, pid, rev, STEPS) for _ in range(5)]
    event = insert_event(store, rows[1])
    with store.transaction() as tx:
        listed = tx.list_proposals(pid, 3, None)
        assert [r.proposal_id for r, _ in listed] == [r.proposal_id for r in reversed(rows)][:3]
        page = tx.list_proposals(pid, 10, listed[-1][0].log_position)
    assert [r.proposal_id for r, _ in page] == [rows[1].proposal_id, rows[0].proposal_id]
    assert page[0][1] == event and page[1][1] is None


def test_one_event_per_proposal(store):
    _, pid, rev = project(store)
    row = insert_record(store, pid, rev, STEPS)
    first = insert_event(store, row)
    with pytest.raises(DuplicateEvent), store.transaction() as tx:
        tx.insert_proposal_event(ProposalEventRow(str(uuid.uuid4()), row.proposal_id, pid, "superseded", ACTOR, None, None, row.proposal_id, T0))
    with store.transaction() as tx:
        assert tx.get_proposal_event(row.proposal_id) == first


def test_a_failed_transaction_stores_no_record(store):
    """The memory store keeps proposals in the transaction copy, so rollback behaves as PostgreSQL's (§15)."""
    _, pid, rev = project(store)
    with pytest.raises(RuntimeError), store.transaction() as tx:
        tx.insert_proposal(_row(pid, rev))
        raise RuntimeError
    with store.transaction() as tx:
        assert tx.list_proposals(pid, 10, None) == []


def _row(pid, rev):
    from homedesign.project.store import ProposalRow

    proposal_id = str(uuid.uuid4())
    return ProposalRow(proposal_id, pid, ACTOR, str(uuid.uuid4()), "sha256:0", rev, "r", proposal_id, None, 1, "e", "e-1",
                       "ai-context-1", "no_change", "x", [], None, "none", [], T0, T0)


# --- §14 item 1: migration and immutability (PostgreSQL only) -------------------------------------------


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE proposals SET request_text = 'x' WHERE project_id = %s",
        "DELETE FROM proposals WHERE project_id = %s",
        "UPDATE proposal_events SET kind = 'applied' WHERE project_id = %s",
        "DELETE FROM proposal_events WHERE project_id = %s",
    ],
)
def test_records_and_events_are_append_only(pg_url, statement):
    from homedesign.project.postgres import PostgresStore

    store = PostgresStore(pg_url)
    _, pid, rev = project(store)
    insert_event(store, insert_record(store, pid, rev, STEPS))
    with psycopg.connect(pg_url) as conn, pytest.raises(psycopg.errors.RestrictViolation):
        conn.execute(statement, (pid,))


@pytest.mark.parametrize("table", ["proposals", "proposal_events"])
def test_truncate_is_rejected(pg_url, table):
    with psycopg.connect(pg_url) as conn, pytest.raises(psycopg.errors.RestrictViolation):
        conn.execute(f"TRUNCATE {table} CASCADE")


def test_a_second_event_aborts_the_transaction(pg_url):
    """§5.3: the unique proposal_id is the backstop; the whole transaction rolls back."""
    from homedesign.project.postgres import PostgresStore

    store = PostgresStore(pg_url)
    _, pid, rev = project(store)
    row = insert_record(store, pid, rev, STEPS)
    insert_event(store, row)
    later = _row(pid, rev)
    with pytest.raises(DuplicateEvent), store.transaction() as tx:
        tx.insert_proposal(later)
        tx.insert_proposal_event(ProposalEventRow(str(uuid.uuid4()), row.proposal_id, pid, "rejected", ACTOR, None, None, None, T0))
    with store.transaction() as tx:
        assert tx.get_proposal(pid, later.proposal_id) is None


CHECK_VIOLATIONS = [
    ("outcome", lambda r: replace(r, outcome="maybe")),
    ("steps unless proposal", lambda r: replace(r, outcome="no_change")),
    ("position 0", lambda r: replace(r, thread_position=0)),
    ("position 11", lambda r: replace(r, thread_position=11)),
    ("first without follows", lambda r: replace(r, thread_position=2)),
    ("thread of a first", lambda r: replace(r, thread_id=str(uuid.uuid4()))),
    ("steps not a list", lambda r: replace(r, steps={"a": 1})),
]


@pytest.mark.parametrize("name, change", CHECK_VIOLATIONS, ids=[n for n, _ in CHECK_VIOLATIONS])
def test_record_checks(pg_url, name, change):
    from homedesign.project.postgres import PostgresStore

    store = PostgresStore(pg_url)
    _, pid, rev = project(store)
    proposal_id = str(uuid.uuid4())
    row = replace(_row(pid, rev), proposal_id=proposal_id, thread_id=proposal_id, outcome="proposal", steps=STEPS)
    with pytest.raises((psycopg.errors.CheckViolation, psycopg.errors.ForeignKeyViolation)), store.transaction() as tx:
        tx.insert_proposal(change(row))


@pytest.mark.parametrize("kind, revision, operation, superseded", [
    ("applied", False, False, False), ("applied", True, False, False), ("rejected", True, False, False),
    ("rejected", False, False, True), ("superseded", False, False, False), ("opened", False, False, False),
])
def test_event_checks(pg_url, kind, revision, operation, superseded):
    from homedesign.project.postgres import PostgresStore

    store = PostgresStore(pg_url)
    svc, pid, rev = project(store)
    row = insert_record(store, pid, rev, STEPS)
    op = svc.list_operations(pid)[0].operation_id
    event = ProposalEventRow(str(uuid.uuid4()), row.proposal_id, pid, kind, ACTOR, rev if revision else None, op if operation else None,
                             row.proposal_id if superseded else None, T0)
    with pytest.raises(psycopg.errors.CheckViolation), store.transaction() as tx:
        tx.insert_proposal_event(event)


def test_migration_0006_on_a_database_at_0005(pg_url):
    """0006 applies on a 0005 database; existing operations keep a null proposal_id."""
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    from homedesign.project.migrate import migrate, migration_files
    from homedesign.project.postgres import PostgresStore

    name = "homedesign_test_m0006"  # name-guarded, like the main test database (MODEL-004 §7)
    url = make_conninfo(pg_url, dbname=name)
    with psycopg.connect(make_conninfo(pg_url, dbname="postgres"), autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    try:
        with psycopg.connect(url, autocommit=True) as conn:
            conn.execute("CREATE TABLE schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
            for version, text in migration_files():
                if version < "0006":
                    with conn.transaction():
                        conn.execute(text)
                        conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
            columns = {r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'operations'")}
            assert "proposal_id" not in columns
            # A project and its operation, as a build at 0005 stored them.
            pid, rev, op = (str(uuid.uuid4()) for _ in range(3))
            with conn.transaction():
                conn.execute("INSERT INTO projects VALUES (%s, %s, 1, now(), %s)", (pid, rev, ACTOR))
                conn.execute("INSERT INTO revisions VALUES (%s, %s, NULL, 1, 3, '{}'::jsonb, 'sha256:0', now())", (rev, pid))
                conn.execute("INSERT INTO operations (operation_id, project_id, actor_id, result, revision_id, created_at)"
                             " VALUES (%s, %s, %s, 'committed', %s, now())", (op, pid, ACTOR, rev))
        applied = migrate(url)  # 0006, then any later migrations (0007_site, SITE-001)
        assert applied[0] == "0006_proposals" and all(v > "0006" for v in applied[1:])
        with psycopg.connect(url) as conn:
            assert conn.execute("SELECT proposal_id FROM operations WHERE operation_id = %s", (op,)).fetchone() == (None,)
        store = PostgresStore(url)
        row = insert_record(store, pid, rev, STEPS)
        with store.transaction() as tx:
            assert tx.get_proposal(pid, row.proposal_id) == row
    finally:
        with psycopg.connect(make_conninfo(pg_url, dbname="postgres"), autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


# --- §14 item 18: the step source -----------------------------------------------------------------------


def test_store_and_memory_sources_agree(store):
    svc, pid, rev = project(store)
    other = create(svc).project_id
    memory = MemoryProposalSource()
    source = StoreProposalSource()
    open_row = insert_record(store, pid, rev, STEPS)
    closed_row = insert_record(store, pid, rev, STEPS)
    insert_event(store, closed_row)
    followed = insert_record(store, pid, rev, STEPS)
    follow_up = insert_record(store, pid, rev, STEPS, follows=followed)
    insert_event(store, followed, "superseded", superseded_by=follow_up.proposal_id)
    no_change = insert_record(store, pid, rev, STEPS, outcome="no_change")
    for row, is_open in ((open_row, True), (closed_row, False), (followed, False), (follow_up, True), (no_change, False)):
        memory.add(row.proposal_id, pid, rev, row.steps, is_open=is_open)
    with store.transaction() as tx:
        for row in (open_row, closed_row, followed, follow_up, no_change):
            assert source.get(tx, pid, row.proposal_id) == memory.get(tx, pid, row.proposal_id)
            assert source.get(tx, other, row.proposal_id) is None is memory.get(tx, other, row.proposal_id)
        assert source.get(tx, pid, str(uuid.uuid4())) is None
        assert source.get(tx, pid, open_row.proposal_id) == ProposalInput(open_row.proposal_id, pid, rev, True, STEPS)
