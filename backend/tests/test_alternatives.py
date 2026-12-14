"""ALT-001 §16: alternatives, choosing, the comparison, targets, and the data readiness list (D138–D142, D169–D172).

Record and status tests run against the memory and PostgreSQL stores. The hand calculations (§14) and the
byte-identical invariant (§8.4) run on the memory store with D142's test data: test tables, the test site, and a
price book with no rows and subcontractors excluded. Test values say nothing about a real building.
"""

from __future__ import annotations

import json
import os
import time
import uuid

import psycopg
import pytest
from hypothesis import given
from hypothesis import strategies as st

from conftest import REPO_ROOT
from homedesign.analysis.settings import AnalysisSettings
from homedesign.dependencies import default_registry
from homedesign.estimating.settings import EstimatingSettings
from homedesign.model import codes
from homedesign.model.commands import CLASSIFICATION, CLASSIFICATION_VERSION, alternative_steps_id, mint, step_command_id
from homedesign.model.jcs import canonical_json
from homedesign.model.schema import Snapshot
from homedesign.project import (
    AlternativeService,
    CommandRejected,
    ComparisonService,
    IdempotencyConflict,
    MemoryStore,
    NotFound,
    ProjectService,
    ReadinessService,
    RevisionConflict,
    StoreAlternativeSource,
    StoreProposalSource,
)
from homedesign.project.comparison import compare_targets, lowest, parse_targets
from homedesign.project.store import AlternativeEventRow, DuplicateAlternative, DuplicateEvent
from proposal_support import insert_event, insert_record
from test_project import ACTOR, ACTOR_B, KEY, T0, at, cid, create, envelope, head, preview_commit
from test_site import standin_lookup

BOOK = {"format": 2, "currency": "USD", "as_of": "2026-12-01", "source": "Owner's book", "geography": "Test", "rows": [],
        "allowances": {"subcontractors": {"excluded": "owner-builder"}}}  # EST-002 §15.1 case B
FIVE = ("timber_schedule", "assembly_schedule", "preliminary_estimate", "structural_checks", "embodied_carbon")
READINESS_FIXTURE = REPO_ROOT / "backend" / "tests" / "fixtures" / "data-readiness-reference-house-001.json"


class Env:
    def __init__(self, store=None, *, tables: str = "test", book: bool = True, site: bool = True) -> None:
        self.store = store or MemoryStore()
        registry = default_registry(analysis=AnalysisSettings(tables), estimating=EstimatingSettings(tables))
        self.svc = ProjectService(self.store, token_key=KEY, registry=registry, site=standin_lookup(),
                                  proposals=StoreProposalSource(), alternatives=StoreAlternativeSource())
        self.alts = AlternativeService(self.svc)
        self.comp = ComparisonService(self.svc, self.alts)
        self.ready = ReadinessService(self.svc)
        self.pid = create(self.svc).project_id
        if book:
            self.svc.set_price_book(self.pid, BOOK, actor_id=ACTOR, now=T0)
        if site:
            from homedesign.site.standin import TEST_SITE

            self.svc.set_site(self.pid, {"latitude": TEST_SITE.latitude, "longitude": TEST_SITE.longitude}, actor_id=ACTOR, now=T0)

    # helpers
    def new(self, label="Mine", origin=None, key=None, actor=ACTOR):
        return self.alts.create(self.pid, {"request_key": key or cid(), "label": label, "origin": origin or {"kind": "user"}}, actor_id=actor, now=T0)

    def ready_made(self, kind, label=None):
        return self.new(label or kind, {"kind": "ready_made", "ready_made": kind})[1]

    def append(self, aid, step, version=None, key=None):
        version = version or self.alts.get(self.pid, aid)["latest_version"]
        return self.alts.append(self.pid, aid, {"request_key": key or cid(), "version": version, "step": step}, actor_id=ACTOR, now=T0)

    def choose(self, aid, version=None):
        version = version or self.alts.get(self.pid, aid)["latest_version"]
        return preview_commit(self.svc, self.pid, envelope(self.svc, self.pid, "ApplyAlternative", {"alternative_id": aid, "version": version}))

    def status(self, aid):
        return self.alts.get(self.pid, aid)["status"]

    def head(self) -> Snapshot:
        return head(self.svc, self.pid)

    def counts(self):
        arts = len(self.store.artifacts) if isinstance(self.store, MemoryStore) else None
        return (len(self.svc.list_revisions(self.pid)), len(self.svc.list_operations(self.pid)), self.svc.get_project(self.pid)["head_revision_id"], arts)


def stud_id(snapshot: Snapshot) -> str:
    return next(e.id for e in snapshot.entities if e.kind == "AssemblyDefinition" and e.family == "STUD_INFILL")


FT = 0.3048
L1_WALL = "wall/axis-y/x3/y1-y2/level-1"  # W 12'-0", H 9'-0", with room for a second window (test_walls_model.py)


def a_wall(snapshot: Snapshot):
    return next(e for e in snapshot.entities if e.kind == "Wall" and e.generation_key == L1_WALL)


def add_window(wall_id, offset=9 * FT, width=1 * FT):
    return {"type": "AddOpening", "args": {"wall_id": wall_id, "opening_kind": "WINDOW", "width_m": width, "height_m": 1 * FT, "sill_height_m": 6 * FT,
                                           "offset_m": offset}}


def rejected_detail(exc) -> list[tuple[str, str]]:
    return [(i.path, i.code) for i in exc.value.result.issues]


# --- 1. records (AC4-07): migration, append-only, idempotency, owner-only -----------------------------------------------------


def test_store_contract(store):
    env = Env(store, book=False, site=False)
    _, record = env.new("First")
    aid = record["alternative_id"]
    with store.transaction() as tx:
        row = tx.get_alternative(env.pid, aid)
        assert row.label == "First" and row.origin == "user" and row.base_revision_id == env.head().revision_id
        assert tx.get_alternative(create(env.svc).project_id, aid) is None  # another project's is None
        assert tx.get_alternative_version(aid).steps == [] and tx.get_alternative_version(aid, 2) is None
        assert [r.alternative_id for r, _, _ in tx.list_alternatives(env.pid)] == [aid]
    with pytest.raises(DuplicateAlternative), store.transaction() as tx:  # a taken key
        tx.insert_alternative(row)
    with pytest.raises((DuplicateAlternative, psycopg.errors.InFailedSqlTransaction)), store.transaction() as tx:  # a taken version
        tx.insert_alternative_version(tx.get_alternative_version(aid))
    event = AlternativeEventRow(str(uuid.uuid4()), aid, env.pid, "discarded", ACTOR, None, None, None, T0)
    with store.transaction() as tx:
        tx.insert_alternative_event(event)
    with pytest.raises(DuplicateEvent), store.transaction() as tx:
        tx.insert_alternative_event(AlternativeEventRow(str(uuid.uuid4()), aid, env.pid, "discarded", ACTOR, None, None, None, T0))
    with store.transaction() as tx:
        assert tx.get_alternative_event(aid) == event
    first = env.comp.set_targets(env.pid, {"format": 1, "carbon_kg": 5}, actor_id=ACTOR, now=T0)
    second = env.comp.set_targets(env.pid, {"format": 1, "carbon_kg": 6}, actor_id=ACTOR, now=T0)
    assert (first["version"], second["version"], first["targets_id"]) == (1, 2, second["targets_id"])
    assert env.comp.get_targets(env.pid)["targets"]["targets"]["carbon_kg"] == 6


@pytest.mark.parametrize("table", ["alternatives", "alternative_versions", "alternative_events", "targets"])
def test_append_only_tables(pg_url, table):
    env = Env(__import__("homedesign.project.postgres", fromlist=["PostgresStore"]).PostgresStore(pg_url), book=False, site=False)
    _, record = env.new()
    env.alts.discard(env.pid, record["alternative_id"], {}, actor_id=ACTOR, now=T0)
    env.comp.set_targets(env.pid, {"format": 1}, actor_id=ACTOR, now=T0)
    for statement in (f"UPDATE {table} SET created_at = created_at" if table != "targets" else "UPDATE targets SET set_at = set_at",
                      f"DELETE FROM {table}", f"TRUNCATE {table} CASCADE"):
        with psycopg.connect(pg_url) as conn, pytest.raises(psycopg.errors.RestrictViolation):
            conn.execute(statement)


def test_migration_0009_checks(pg_url):
    """The kept event names its alternative, and only it does; origins tie to their fields."""
    from homedesign.project.postgres import PostgresStore

    store = PostgresStore(pg_url)
    env = Env(store, book=False, site=False)
    rev = env.head().revision_id
    proposal = insert_record(store, env.pid, rev, [])
    with psycopg.connect(pg_url) as conn, pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("INSERT INTO proposal_events (event_id, proposal_id, project_id, kind, actor_id, created_at)"
                     " VALUES (%s, %s, %s, 'kept', %s, now())", (str(uuid.uuid4()), proposal.proposal_id, env.pid, ACTOR))
    with psycopg.connect(pg_url) as conn, pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("INSERT INTO alternatives (alternative_id, project_id, actor_id, request_key, request_hash, label, base_revision_id, origin,"
                     " created_at) VALUES (%s, %s, %s, %s, 'h', 'x', %s, 'ready_made', now())",
                     (str(uuid.uuid4()), env.pid, ACTOR, str(uuid.uuid4()), rev))
    with psycopg.connect(pg_url) as conn:
        columns = {r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'operations'")}
    assert "alternative_id" in columns


def test_idempotent_create_append_remove_recreate(store):
    env = Env(store, book=False, site=False)
    key = cid()
    status, first = env.new("Same", key=key)
    status2, again = env.new("Same", key=key)
    assert (status, status2, again["replayed"], again["alternative_id"]) == (201, 200, True, first["alternative_id"])
    with pytest.raises(IdempotencyConflict):
        env.new("Different", key=key)
    aid = first["alternative_id"]
    step = add_window(a_wall(env.head()).id)
    k = cid()
    s1, v2 = env.append(aid, step, version=1, key=k)
    s2, v2b = env.append(aid, step, version=1, key=k)
    assert (s1, s2, v2["version"], v2b["version"], v2b["replayed"]) == (201, 200, 2, 2, True)
    with pytest.raises(IdempotencyConflict):
        env.append(aid, {**step, "args": {**step["args"], "offset_m": 2.0}}, version=1, key=k)
    k2 = cid()
    r1 = env.alts.remove_last(env.pid, aid, {"request_key": k2, "version": 2}, actor_id=ACTOR, now=T0)
    r2 = env.alts.remove_last(env.pid, aid, {"request_key": k2, "version": 2}, actor_id=ACTOR, now=T0)
    assert (r1[0], r2[0], r1[1]["version"], r1[1]["steps"], r2[1]["replayed"]) == (201, 200, 3, [], True)
    env.svc.commit(env.pid, envelope(env.svc, env.pid, "AddSection", {"nominal_label": "x", "actual_width_m": 0.1, "actual_depth_m": 0.2}),
                   actor_id=ACTOR, now=T0)
    k3 = cid()
    c1 = env.alts.recreate(env.pid, aid, {"request_key": k3}, actor_id=ACTOR, now=T0)
    c2 = env.alts.recreate(env.pid, aid, {"request_key": k3}, actor_id=ACTOR, now=T0)
    assert (c1[0], c2[0], c2[1]["replayed"], c1[1]["origin"]) == (201, 200, True, {"kind": "recreated", "recreated_from": aid,
                                                                                    "recreated_from_version": 3})
    with pytest.raises(IdempotencyConflict):
        env.alts.recreate(env.pid, aid, {"request_key": k3, "label": "Other"}, actor_id=ACTOR, now=T0)


def test_bodies_are_strict():
    env = Env(book=False, site=False)
    for body, expected in (
        ({"request_key": cid(), "origin": {"kind": "user"}}, ("label", codes.MISSING_FIELD)),
        ({"request_key": cid(), "label": " ", "origin": {"kind": "user"}}, ("label", codes.EMPTY_TEXT)),
        ({"request_key": cid(), "label": "x" * 81, "origin": {"kind": "user"}}, ("label", codes.PAYLOAD_LIMIT_EXCEEDED)),
        ({"request_key": "nope", "label": "x", "origin": {"kind": "user"}}, ("request_key", codes.INVALID_UUID)),
        ({"request_key": cid(), "label": "x", "origin": {"kind": "recreated"}}, ("origin.kind", codes.INVALID_ENUM)),
        ({"request_key": cid(), "label": "x", "origin": {"kind": "ready_made", "ready_made": "x"}}, ("origin.ready_made", codes.INVALID_ENUM)),
        ({"request_key": cid(), "origin": {"kind": "proposal", "proposal_id": "x"}}, ("origin.proposal_id", codes.INVALID_UUID)),
        ({"request_key": cid(), "label": "x", "origin": {"kind": "user"}, "extra": 1}, ("extra", codes.UNKNOWN_FIELD)),
    ):
        with pytest.raises(CommandRejected) as exc:
            env.alts.create(env.pid, body, actor_id=ACTOR, now=T0)
        assert expected in rejected_detail(exc), body
    _, record = env.new("  Trimmed  ")
    assert record["label"] == "Trimmed"


# --- 2. building in the editors (AC4-07) ----------------------------------------------------------------------------------------


def test_step_preview_equals_propose_on_the_candidate():
    env = Env(book=False, site=False)
    _, record = env.new()
    aid = record["alternative_id"]
    wall = a_wall(env.head())
    env.append(aid, add_window(wall.id))
    candidate = env.alts.candidate(env.pid, aid, None, now=T0).snapshot
    step = {"type": "SetWallAssembly", "args": {"assembly_definition_id": stud_id(candidate)}}
    before = env.counts()
    preview = env.alts.preview_step(env.pid, aid, {"version": 2, "step": step}, now=T0)
    assert env.counts() == before  # writes nothing
    from homedesign.model.commands import propose

    row = env.alts.candidate(env.pid, aid, None, now=T0).row
    apply_id = alternative_steps_id(env.pid, ACTOR, aid)
    command = {"command_id": step_command_id(env.pid, ACTOR, apply_id, 1), "project_id": env.pid, "base_revision_id": candidate.revision_id,
               "type": step["type"], "args": step["args"]}
    direct = propose(candidate, command, actor_id=row.actor_id, at="2026-11-19T12:00:00.000000Z").change
    assert preview == direct.to_preview_dict() | {"impacted_artifacts": preview["impacted_artifacts"]}
    assert "preview_token" not in preview and preview["classification"] == "consequential"
    assert "assembly_schedule" in preview["impacted_artifacts"]


def test_append_validates_refuses_and_writes_only_records():
    env = Env(book=False, site=False)
    _, record = env.new()
    aid = record["alternative_id"]
    wall = a_wall(env.head())
    before = env.counts()
    with pytest.raises(CommandRejected) as exc:  # a refused step: D100's paths at steps[k], nothing stored
        env.append(aid, add_window(wall.id, offset=-5.0))
    assert any(p.startswith("steps[0]") or "steps[0]" in r for i in exc.value.result.issues for p, r in [(i.path, i.related_paths)])
    assert env.alts.get(env.pid, aid)["latest_version"] == 1
    _, v2 = env.append(aid, add_window(wall.id))
    with pytest.raises(CommandRejected) as exc:  # a no-op on the candidate
        env.append(aid, {"type": "SetConnectionType", "args": {"junction_class": "brace", "connection_type": "PEGGED_MORTISE_TENON"}})
    assert rejected_detail(exc) == [("step", codes.ALTERNATIVE_STEP_NOOP)]
    with pytest.raises(CommandRejected) as exc:  # a stale version: 409
        env.append(aid, {"type": "SetConnectionType", "args": {"junction_class": "brace", "connection_type": "STEEL_KNIFE_PLATE"}}, version=1)
    assert exc.value.http_status == 409 and exc.value.code == codes.ALTERNATIVE_VERSION_CONFLICT
    assert rejected_detail(exc) == [("version", codes.ALTERNATIVE_VERSION_CONFLICT)] and exc.value.result.issues[0].value == 2
    assert env.counts()[:3] == before[:3]  # the head, revisions, and operations are unchanged


def test_twenty_one_steps_are_refused():
    env = Env(book=False, site=False)
    _, record = env.new()
    aid = record["alternative_id"]
    for k in range(20):
        env.append(aid, {"type": "AddSection", "args": {"nominal_label": f"s{k}", "actual_width_m": 0.1 + k / 1000, "actual_depth_m": 0.2}})
    with pytest.raises(CommandRejected) as exc:
        env.append(aid, {"type": "AddSection", "args": {"nominal_label": "s20", "actual_width_m": 0.5, "actual_depth_m": 0.2}})
    assert rejected_detail(exc) == [("steps", codes.PROPOSAL_STEP_COUNT)]


# --- 3. IDs and references (§5.3) -----------------------------------------------------------------------------------------------


def test_references_and_ids_everywhere():
    env = Env()
    _, record = env.new("Window")
    aid = record["alternative_id"]
    wall = a_wall(env.head())
    env.append(aid, add_window(wall.id))
    candidate = env.alts.candidate(env.pid, aid, None, now=T0).snapshot
    opening = next(e.id for e in candidate.entities if e.kind == "Opening" and e.id not in {o.id for o in env.head().entities if o.kind == "Opening"})
    expected = mint("entity", env.pid, ACTOR, step_command_id(env.pid, ACTOR, alternative_steps_id(env.pid, ACTOR, aid), 0), "opening")
    assert opening == expected
    _, v3 = env.append(aid, {"type": "SetOpening", "args": {"opening_id": opening, "width_m": 1.25 * FT, "height_m": 1 * FT, "sill_height_m": 6 * FT,
                                                            "offset_m": 9 * FT}})
    assert v3["steps"][1]["args"]["opening_id"] == {"created_by_step": 0}  # never an ID that exists only on the candidate
    snap = json.loads(env.alts.snapshot(env.pid, aid, None, now=T0))
    assert any(e["id"] == opening and e["width_m"] == 1.25 * FT for e in snap["entities"])
    views = env.alts.views(env.pid, aid, None, now=T0)
    assert opening in json.dumps(views["plan2d"]["payload"])
    env.choose(aid)
    assert any(e.id == opening and e.width_m == 1.25 * FT for e in env.head().entities)


# --- 4. keeping (AC4-07) --------------------------------------------------------------------------------------------------------


def test_keeping_a_proposal():
    env = Env(book=False, site=False)
    rev = env.head().revision_id
    steps = [{"type": "AddSection", "args": {"nominal_label": "10x10", "actual_width_m": 0.2413, "actual_depth_m": 0.2413}}]
    proposal = insert_record(env.store, env.pid, rev, steps, request_text="Add a ten by ten section " + "x" * 100)
    status, record = env.alts.create(env.pid, {"request_key": cid(), "origin": {"kind": "proposal", "proposal_id": proposal.proposal_id}},
                                      actor_id=ACTOR, now=T0)
    assert status == 201 and record["steps"] == steps and len(record["label"]) == 80 and record["label"].startswith("Add a ten")
    assert [w["code"] for w in record["warnings"]] == ["PRELIMINARY_UNVERIFIED", "AI_GENERATED_UNVERIFIED"]
    from homedesign.project import ProposalService

    proposals = ProposalService(env.svc, engine=None, limiter=None)  # the AI off: keeping needs no engine (D111)
    kept = proposals.get(env.pid, proposal.proposal_id)
    assert (kept["status"], kept["alternative_id"]) == ("kept", record["alternative_id"])
    with pytest.raises(CommandRejected) as exc:  # kept proposals cannot also be applied
        preview_commit(env.svc, env.pid, envelope(env.svc, env.pid, "ApplyProposal", {"proposal_id": proposal.proposal_id}))
    assert rejected_detail(exc) == [("args.proposal_id", codes.PROPOSAL_NOT_OPEN)]
    with pytest.raises(CommandRejected) as exc:  # nor kept twice
        env.alts.create(env.pid, {"request_key": cid(), "origin": {"kind": "proposal", "proposal_id": proposal.proposal_id}}, actor_id=ACTOR, now=T0)
    assert rejected_detail(exc) == [("origin.proposal_id", codes.PROPOSAL_NOT_OPEN)]
    closed = insert_record(env.store, env.pid, rev, steps)
    insert_event(env.store, closed)
    with pytest.raises(CommandRejected):
        env.alts.create(env.pid, {"request_key": cid(), "origin": {"kind": "proposal", "proposal_id": closed.proposal_id}}, actor_id=ACTOR, now=T0)
    stale = insert_record(env.store, env.pid, rev, steps)
    env.svc.commit(env.pid, envelope(env.svc, env.pid, "AddSection", {"nominal_label": "y", "actual_width_m": 0.1, "actual_depth_m": 0.2}),
                   actor_id=ACTOR, now=T0)
    with pytest.raises(CommandRejected):  # superseded: the head moved
        env.alts.create(env.pid, {"request_key": cid(), "origin": {"kind": "proposal", "proposal_id": stale.proposal_id}}, actor_id=ACTOR, now=T0)
    # appended steps keep the AI warning, and ApplyAlternative's preview carries it
    _, again = env.alts.create(env.pid, {"request_key": cid(), "origin": {"kind": "proposal", "proposal_id": insert_record(
        env.store, env.pid, env.head().revision_id, steps).proposal_id}}, actor_id=ACTOR, now=T0)
    env.append(again["alternative_id"], {"type": "AddSection", "args": {"nominal_label": "z", "actual_width_m": 0.3, "actual_depth_m": 0.2}})
    p = env.svc.preview(env.pid, envelope(env.svc, env.pid, "ApplyAlternative", {"alternative_id": again["alternative_id"], "version": 2}),
                        actor_id=ACTOR, now=T0)
    assert [w["code"] for w in p.body["warnings"]] == ["PRELIMINARY_UNVERIFIED", "AI_GENERATED_UNVERIFIED"]


# --- 5. ready-made (AC4-07) -------------------------------------------------------------------------------------------------------


def test_ready_made_offers():
    env = Env(book=False, site=False)
    offers = env.alts.ready_made(env.pid)["offers"]
    assert [(o["kind"], o["label"], len(o["steps"])) for o in offers] == [("other_wall_assembly", "Stud infill walls", 1),
                                                                          ("engineered_connections", "All engineered connections", 7)]
    assert offers[0]["steps"] == [{"type": "SetWallAssembly", "args": {"assembly_definition_id": stud_id(env.head())}}]
    assert [s["args"] for s in offers[1]["steps"]] == [
        {"junction_class": c, "connection_type": t} for c, t in (("post-beam", "STEEL_KNIFE_PLATE"), ("post-sill", "STEEL_KNIFE_PLATE"),
                                                                 ("brace", "STEEL_KNIFE_PLATE"), ("joist-beam", "JOIST_HANGER"),
                                                                 ("rafter-peak", "STEEL_KNIFE_PLATE"), ("rafter-foot", "STEEL_KNIFE_PLATE"),
                                                                 ("purlin-rafter", "STEEL_KNIFE_PLATE"))]
    with pytest.raises(CommandRejected) as exc:
        env.new("x", {"kind": "ready_made", "ready_made": "traditional_connections"})
    assert rejected_detail(exc) == [("origin.ready_made", codes.READY_MADE_NOT_OFFERED)]
    # stud infill, and a mixed connection set
    preview_commit(env.svc, env.pid, envelope(env.svc, env.pid, "SetWallAssembly", {"assembly_definition_id": stud_id(env.head())}))
    preview_commit(env.svc, env.pid, envelope(env.svc, env.pid, "SetConnectionType", {"junction_class": "brace", "connection_type": "STEEL_KNIFE_PLATE"}))
    offers = {o["kind"]: o for o in env.alts.ready_made(env.pid)["offers"]}
    assert offers["other_wall_assembly"]["label"] == "Straw bale walls"
    assert len(offers["engineered_connections"]["steps"]) == 6
    assert offers["traditional_connections"]["steps"] == [{"type": "SetConnectionType", "args": {"junction_class": "brace",
                                                                                                 "connection_type": "PEGGED_MORTISE_TENON"}}]
    record = env.ready_made("traditional_connections", "Back")
    assert record["steps"] == offers["traditional_connections"]["steps"] and record["origin"] == {"kind": "ready_made",
                                                                                                   "ready_made": "traditional_connections"}


# --- 6. limit, status, recreate, discard (D169–D171) ---------------------------------------------------------------------------------


def test_limit_and_statuses(store):
    env = Env(store, book=False, site=False)
    ids = [env.new(f"a{i}")[1]["alternative_id"] for i in range(3)]
    with pytest.raises(CommandRejected) as exc:
        env.new("fourth")
    assert rejected_detail(exc) == [("", codes.ALTERNATIVE_LIMIT)] and exc.value.result.issues[0].value == 3
    env.alts.discard(env.pid, ids[0], {}, actor_id=ACTOR, now=T0)
    again = env.alts.discard(env.pid, ids[0], {}, actor_id=ACTOR, now=T0)  # harmless
    assert again["status"] == "discarded"
    fourth = env.new("fourth")[1]["alternative_id"]
    with pytest.raises(CommandRejected):
        env.alts.append(env.pid, ids[0], {"request_key": cid(), "version": 1, "step": add_window(a_wall(env.head()).id)}, actor_id=ACTOR, now=T0)
    # the head moves: every open alternative is out of date, frees its place, and cannot be chosen
    preview_commit(env.svc, env.pid, envelope(env.svc, env.pid, "SetConnectionType", {"junction_class": "brace", "connection_type": "STEEL_KNIFE_PLATE"}))
    assert [env.status(a) for a in (*ids, fourth)] == ["discarded", "out_of_date", "out_of_date", "out_of_date"]
    fresh = [env.new(f"b{i}")[1]["alternative_id"] for i in range(3)]
    with pytest.raises(CommandRejected):
        env.alts.recreate(env.pid, ids[1], {"request_key": cid()}, actor_id=ACTOR, now=T0)  # the limit counts recreating too
    env.alts.discard(env.pid, fresh[0], {}, actor_id=ACTOR, now=T0)
    with pytest.raises(CommandRejected) as exc:
        env.alts.recreate(env.pid, fresh[1], {"request_key": cid()}, actor_id=ACTOR, now=T0)
    assert rejected_detail(exc) == [("", codes.ALTERNATIVE_NOT_OUT_OF_DATE)]
    with pytest.raises(CommandRejected) as exc:
        env.alts.recreate(env.pid, ids[0], {"request_key": cid()}, actor_id=ACTOR, now=T0)
    assert rejected_detail(exc) == [("", codes.ALTERNATIVE_NOT_OPEN)]
    listed = env.alts.list(env.pid)["alternatives"]
    assert [a["alternative_id"] for a in listed] == [*reversed(fresh), fourth, *reversed(ids)]  # newest first
    page = env.alts.list(env.pid, "2")
    assert len(page["alternatives"]) == 2 and env.alts.list(env.pid, "2", page["next_before"])["alternatives"][0]["alternative_id"] == fresh[0]


def test_recreate_is_all_or_nothing():
    env = Env(book=False, site=False)
    wall = a_wall(env.head())
    _, record = env.new("Window")
    aid = record["alternative_id"]
    env.append(aid, add_window(wall.id))
    env.append(aid, {"type": "AddSection", "args": {"nominal_label": "r", "actual_width_m": 0.11, "actual_depth_m": 0.2}})
    # the head gets a window at the same place, so the alternative's opening now overlaps
    preview_commit(env.svc, env.pid, envelope(env.svc, env.pid, "AddOpening", add_window(wall.id, offset=9.1 * FT)["args"]))
    assert env.status(aid) == "out_of_date"
    before = env.alts.list(env.pid)["alternatives"]
    with pytest.raises(CommandRejected) as exc:
        env.alts.recreate(env.pid, aid, {"request_key": cid()}, actor_id=ACTOR, now=T0)
    assert any("steps[0]" in (i.path, *i.related_paths) for i in exc.value.result.issues)  # the failing step's path (D100)
    assert env.alts.list(env.pid)["alternatives"] == before  # nothing stored
    # remove-last on an out-of-date alternative is refused; discard is not
    with pytest.raises(CommandRejected) as exc:
        env.alts.remove_last(env.pid, aid, {"request_key": cid(), "version": 3}, actor_id=ACTOR, now=T0)
    assert rejected_detail(exc) == [("", codes.ALTERNATIVE_NOT_OPEN)]
    # an alternative whose steps still apply is recreated with every step
    _, other = env.new("Section")
    env.append(other["alternative_id"], {"type": "AddSection", "args": {"nominal_label": "q", "actual_width_m": 0.12, "actual_depth_m": 0.2}})
    env.svc.commit(env.pid, envelope(env.svc, env.pid, "AddSection", {"nominal_label": "h", "actual_width_m": 0.13, "actual_depth_m": 0.2}),
                   actor_id=ACTOR, now=T0)
    _, re = env.alts.recreate(env.pid, other["alternative_id"], {"request_key": cid(), "label": "Again"}, actor_id=ACTOR, now=T0)
    assert re["steps"] == env.alts.get(env.pid, other["alternative_id"])["steps"] and re["label"] == "Again" and re["status"] == "open"
    assert env.status(other["alternative_id"]) == "out_of_date"


def test_remove_last():
    env = Env(book=False, site=False)
    _, record = env.new()
    aid = record["alternative_id"]
    with pytest.raises(CommandRejected) as exc:
        env.alts.remove_last(env.pid, aid, {"request_key": cid(), "version": 1}, actor_id=ACTOR, now=T0)
    assert rejected_detail(exc) == [("steps", codes.PROPOSAL_STEP_COUNT)]
    env.append(aid, add_window(a_wall(env.head()).id))
    env.append(aid, {"type": "AddSection", "args": {"nominal_label": "r", "actual_width_m": 0.11, "actual_depth_m": 0.2}})
    with pytest.raises(CommandRejected) as exc:
        env.alts.remove_last(env.pid, aid, {"request_key": cid(), "version": 2}, actor_id=ACTOR, now=T0)
    assert exc.value.http_status == 409
    _, v4 = env.alts.remove_last(env.pid, aid, {"request_key": cid(), "version": 3}, actor_id=ACTOR, now=T0)
    assert (v4["version"], v4["change"], [s["type"] for s in v4["steps"]]) == (4, "removed_last", ["AddOpening"])
    assert [s["type"] for s in env.alts.get(env.pid, aid, "3")["steps"]] == ["AddOpening", "AddSection"]  # every version is kept


# --- 7. choosing (AC4-09) ----------------------------------------------------------------------------------------------------------------


def test_choosing(store):
    env = Env(store, book=False, site=False)
    a = env.ready_made("other_wall_assembly")["alternative_id"]
    b = env.ready_made("engineered_connections")["alternative_id"]
    base = env.head()
    command = envelope(env.svc, env.pid, "ApplyAlternative", {"alternative_id": b, "version": 1})
    preview = env.svc.preview(env.pid, command, actor_id=ACTOR, now=T0)
    assert preview.body["classification"] == "consequential" and preview.body["classification_version"] == "vs04-change-classes-1"
    assert [s["type"] for s in preview.body["steps"]] == ["SetConnectionType"] * 7 and preview.body["connections"]["updated"].__len__() == 312
    from homedesign.project import PreviewRequired

    with pytest.raises(PreviewRequired):
        env.svc.commit(env.pid, command, actor_id=ACTOR, now=T0)
    revisions, operations = len(env.svc.list_revisions(env.pid)), len(env.svc.list_operations(env.pid))
    result = env.svc.commit(env.pid, command, preview.preview_token, actor_id=ACTOR, now=T0)
    assert result.http_status == 201 and len(env.svc.list_revisions(env.pid)) == revisions + 1
    ops = env.svc.list_operations(env.pid)
    assert len(ops) == operations + 1 and ops[-1].alternative_id == b and ops[-1].classification_version == CLASSIFICATION_VERSION
    record = env.alts.get(env.pid, b)
    assert (record["status"], record["revision_id"]) == ("chosen", result.revision_id) and env.status(a) == "out_of_date"
    assert env.svc.list_revisions(env.pid)[-1]["alternative_id"] == b and env.svc.list_revisions(env.pid)[0]["alternative_id"] is None
    # an out-of-date alternative is never applied to the new head
    with pytest.raises(RevisionConflict):
        env.svc.preview(env.pid, envelope(env.svc, env.pid, "ApplyAlternative", {"alternative_id": a, "version": 1}), actor_id=ACTOR, now=T0)
    with pytest.raises(CommandRejected) as exc:  # chosen: not open
        env.svc.preview(env.pid, envelope(env.svc, env.pid, "ApplyAlternative", {"alternative_id": b, "version": 1}), actor_id=ACTOR, now=T0)
    assert rejected_detail(exc) == [("args.alternative_id", codes.ALTERNATIVE_NOT_OPEN)]
    # one UndoToRevision restores the design before; the alternative stays chosen
    preview_commit(env.svc, env.pid, envelope(env.svc, env.pid, "UndoToRevision", {"target_revision_id": base.revision_id}))
    from homedesign.model.commands import content_equal

    assert content_equal(env.head(), base) and env.status(b) == "chosen"


def test_choosing_refusals():
    env = Env(book=False, site=False)
    _, empty = env.new("Empty")
    with pytest.raises(CommandRejected) as exc:
        env.choose(empty["alternative_id"], version=1)
    assert rejected_detail(exc) == [("steps", codes.PROPOSAL_STEP_COUNT)]
    b = env.ready_made("engineered_connections")["alternative_id"]
    env.append(b, {"type": "AddSection", "args": {"nominal_label": "r", "actual_width_m": 0.11, "actual_depth_m": 0.2}})
    with pytest.raises(CommandRejected) as exc:
        env.choose(b, version=1)
    assert exc.value.http_status == 409 and rejected_detail(exc) == [("args.version", codes.ALTERNATIVE_VERSION_CONFLICT)]
    with pytest.raises(CommandRejected) as exc:
        env.choose(str(uuid.uuid4()), version=1)
    assert rejected_detail(exc) == [("args.alternative_id", codes.DANGLING_REFERENCE)]
    other = Env(env.store, book=False, site=False)
    with pytest.raises(CommandRejected) as exc:  # another project's alternative looks missing
        preview_commit(other.svc, other.pid, envelope(other.svc, other.pid, "ApplyAlternative", {"alternative_id": b, "version": 2}))
    assert rejected_detail(exc) == [("args.alternative_id", codes.DANGLING_REFERENCE)]
    # a rejected commit attempt names the alternative in its audit row (§4)
    with pytest.raises(CommandRejected):
        env.svc.commit(env.pid, envelope(env.svc, env.pid, "ApplyAlternative", {"alternative_id": b, "version": 1}), actor_id=ACTOR, now=T0)
    assert env.svc.list_operations(env.pid)[-1].alternative_id == b and env.svc.list_operations(env.pid)[-1].result == "rejected"


def test_a_noop_alternative_commits_as_a_noop():
    env = Env(book=False, site=False)
    _, record = env.new("Round trip")
    aid = record["alternative_id"]
    env.append(aid, {"type": "SetConnectionType", "args": {"junction_class": "brace", "connection_type": "STEEL_KNIFE_PLATE"}})
    env.append(aid, {"type": "SetConnectionType", "args": {"junction_class": "brace", "connection_type": "PEGGED_MORTISE_TENON"}})
    head_before = env.head().revision_id
    result = env.svc.commit(env.pid, envelope(env.svc, env.pid, "ApplyAlternative", {"alternative_id": aid, "version": 3}), actor_id=ACTOR, now=T0)
    assert result.is_noop and env.head().revision_id == head_before and env.status(aid) == "open"
    assert env.svc.list_operations(env.pid)[-1].result == "noop" and env.svc.list_operations(env.pid)[-1].alternative_id == aid


def test_classification_table():
    assert CLASSIFICATION_VERSION == "vs04-change-classes-1" and CLASSIFICATION["ApplyAlternative"] == "consequential"


# --- 8., 9. the same figures (AC4-08) and the hand calculations (§14) --------------------------------------------------------------------


@pytest.fixture(scope="module")
def reference():
    """Reference House 001 v3 with D142's test data, A ("Stud infill walls") and B ("All engineered connections")."""
    env = Env()
    a = env.ready_made("other_wall_assembly", "Stud infill walls")
    b = env.ready_made("engineered_connections", "All engineered connections")
    env.comp.set_targets(env.pid, {"format": 1, "budget": {"currency": "USD", "amount_minor": 16_000_000}, "carbon_kg": 10_400,
                                   "wall_u_value_w_m2_k": 0.2}, actor_id=ACTOR, now=T0)
    return env, a["alternative_id"], b["alternative_id"], env.comp.compare(env.pid, actor_id=ACTOR, now=T0)


def test_hand_calculations_columns(reference):
    _, a, b, comparison = reference
    current, ca, cb = comparison["columns"]
    assert [c["source"].get("alternative_id") for c in comparison["columns"]] == [None, a, b]
    assert [c["cost"]["totals"] for c in (current, ca, cb)] == [
        {"low_minor": 17_955_753, "high_minor": 35_281_778, "currency": "USD"},
        {"low_minor": 18_085_880, "high_minor": 35_556_275, "currency": "USD"},
        {"low_minor": 15_997_753, "high_minor": 31_057_778, "currency": "USD"}]
    assert [c["carbon"]["totals"] for c in (current, ca, cb)] == [{"low_kg": 5380, "high_kg": 10358}, {"low_kg": 4207, "high_kg": 7831},
                                                                   {"low_kg": 10540, "high_kg": 20366}]
    assert [c["carbon"]["stored"]["total"] for c in (current, ca, cb)] == [{"low_kg": 25209, "high_kg": 29050}, {"low_kg": 21064, "high_kg": 24138},
                                                                           {"low_kg": 25209, "high_kg": 29050}]
    for c in (current, ca, cb):
        s = c["structure"]
        assert (s["checked"], s["within_estimated_loads"], s["over_capacity"], s["not_checked"], s["missing_information"],
                s["connections_not_checked"], s["over_capacity_flag"]) == (108, 61, 47, 85, 0, 312, True)
        assert c["heat_loss"]["status"] == "missing_information" and c["heat_loss"]["u_value_w_m2_k"] is None
        assert c["quantities"]["frame_timber_volume_m3"] == 20.012929284061514
        assert c["quantities"]["net_wall_area_m2"] == 187.29252863999997
        assert c["cost"]["status"] == "complete" and c["carbon"]["status"] == "complete"
    traditional = [{"connection_type": "BRIDLE", "count": 4}, {"connection_type": "HOUSED_DOVETAIL", "count": 60},
                   {"connection_type": "PEGGED_MORTISE_TENON", "count": 248}]
    assert current["quantities"]["connections_by_type"] == traditional == ca["quantities"]["connections_by_type"]
    assert cb["quantities"]["connections_by_type"] == [{"connection_type": "JOIST_HANGER", "count": 60}, {"connection_type": "STEEL_KNIFE_PLATE", "count": 252}]
    assert current["changes"] is None
    assert (ca["changes"]["walls"], ca["changes"]["wall_framing"], ca["changes"]["members"], ca["changes"]["connections"]) == (
        {"added": 0, "removed": 0, "updated": 20}, {"added": 246, "removed": 79, "updated": 0}, {"added": 0, "removed": 0, "updated": 0},
        {"added": 0, "removed": 0, "updated": 0})
    assert (cb["changes"]["connections"], cb["changes"]["walls"], cb["changes"]["wall_framing"], cb["changes"]["members"]) == (
        {"added": 0, "removed": 0, "updated": 312}, {"added": 0, "removed": 0, "updated": 0}, {"added": 0, "removed": 0, "updated": 0},
        {"added": 0, "removed": 0, "updated": 0})
    assert comparison["lowest_cost"] == {"result": "ranges_overlap", "column": None, "over_capacity": None}
    assert comparison["lowest_carbon"] == {"result": "ranges_overlap", "column": None, "over_capacity": None}
    assert [w["code"] for w in comparison["warnings"]] == ["PRELIMINARY_UNVERIFIED", "TEST_VALUES"]
    text = json.dumps(comparison).lower()
    assert not any(word in text for word in ("balanced", "saves", "score", "compliant", "adequate", "\"pass\""))


def test_hand_calculations_targets(reference):
    _, _, _, comparison = reference
    words = [{k: v["text"] for k, v in c["targets"].items()} for c in comparison["columns"]]
    assert words == [
        {"budget": "Over target", "carbon": "Within target", "wall_heat_loss": "Missing information"},
        {"budget": "Over target", "carbon": "Within target", "wall_heat_loss": "Missing information"},
        {"budget": "Range straddles target", "carbon": "Over target", "wall_heat_loss": "Missing information"}]
    assert comparison["targets"]["version"] == 1


def test_current_and_b_only(reference):
    env, _, b, _ = reference
    comparison = env.comp.compare(env.pid, b, actor_id=ACTOR, now=T0)
    assert comparison["lowest_carbon"] == {"result": "lowest", "column": 0, "over_capacity": True}
    assert comparison["lowest_cost"]["result"] == "ranges_overlap"
    alone = env.comp.compare(env.pid, "", actor_id=ACTOR, now=T0)
    assert len(alone["columns"]) == 1 and alone["lowest_cost"] is None and alone["lowest_carbon"] is None


def test_comparison_writes_nothing(reference):
    env, a, b, _ = reference
    before = (env.counts(), json.dumps(env.alts.list(env.pid), sort_keys=True))
    env.comp.compare(env.pid, actor_id=ACTOR, now=T0)
    env.alts.artifact(env.pid, a, "structural_checks", None, now=T0)
    assert (env.counts(), json.dumps(env.alts.list(env.pid), sort_keys=True)) == before


def test_comparison_refusals(reference):
    env, a, _, _ = reference
    for value, expected in (("x", ("alternatives[0]", codes.INVALID_UUID)), (f"{a},{a}", ("alternatives[1]", codes.DUPLICATE_ID)),
                            (str(uuid.uuid4()), ("alternatives[0]", codes.DANGLING_REFERENCE))):
        with pytest.raises(CommandRejected) as exc:
            env.comp.compare(env.pid, value, actor_id=ACTOR, now=T0)
        assert rejected_detail(exc) == [expected]


@pytest.mark.parametrize("which", ["a", "b"])
def test_same_figures_as_the_chosen_revision(which):
    """§8.4 (AC4-08): each of the five payloads and fingerprints in a column equals the chosen revision's, byte for byte."""
    env = Env()
    a = env.ready_made("other_wall_assembly")["alternative_id"]
    b = env.ready_made("engineered_connections")["alternative_id"]
    target = a if which == "a" else b
    if which == "a":  # with a created record too: a window, then the wall assembly
        env.append(a, add_window(a_wall(env.head()).id))
    column = env.comp.column_envelopes(env.pid, target, actor_id=ACTOR, now=T0)
    compared = env.comp.compare(env.pid, actor_id=ACTOR, now=T0)
    fingerprints = next(c["artifacts"] for c in compared["columns"] if c["source"].get("alternative_id") == target)
    env.choose(target)
    for kind in FIVE:
        stored = env.svc.artifacts.get_artifact(env.pid, kind, now=at(5))
        assert canonical_json(stored["payload"]) == canonical_json(column[kind]["payload"]), kind
        assert stored["input_fingerprint"] == column[kind]["input_fingerprint"] == fingerprints[kind]["input_fingerprint"], kind


def test_same_figures_over_a_command_sequence():
    """§16 item 8, over a sequence of the property suites' commands: section, opening, roof, frame parameters."""
    env = Env(book=False)
    _, record = env.new("Many")
    aid = record["alternative_id"]
    snap = env.head()
    wall = a_wall(snap)
    for step in (
        {"type": "AddSection", "args": {"nominal_label": "9x9", "actual_width_m": 0.2286, "actual_depth_m": 0.2286}},
        add_window(wall.id),
        {"type": "SetGableRoofParameters", "args": {"pitch_rad": 0.55, "eave_overhang_m": 0.5}},
        {"type": "SetConnectionType", "args": {"junction_class": "joist-beam", "connection_type": "JOIST_HANGER"}},
        {"type": "SetMemberSection", "args": {"role": "POST", "section_id": {"created_by_step": 0}}},
    ):
        env.append(aid, step)
    column = env.comp.column_envelopes(env.pid, aid, actor_id=ACTOR, now=T0)
    env.choose(aid)
    for kind in FIVE:
        stored = env.svc.artifacts.get_artifact(env.pid, kind, now=at(5))
        assert canonical_json(stored["payload"]) == canonical_json(column[kind]["payload"]) and stored["input_fingerprint"] == column[kind]["input_fingerprint"]


def test_choosing_b_then_recreating_a():
    env = Env()
    a = env.ready_made("other_wall_assembly")["alternative_id"]
    b = env.ready_made("engineered_connections")["alternative_id"]
    head_before = env.head().revision_id
    env.choose(b)
    assert env.status(a) == "out_of_date" and env.head().revision_id != head_before
    _, re = env.alts.recreate(env.pid, a, {"request_key": cid()}, actor_id=ACTOR, now=T0)
    head_now = env.head().revision_id
    comparison = env.comp.compare(env.pid, actor_id=ACTOR, now=T0)
    assert env.head().revision_id == head_now  # recreating and comparing change no head
    column = comparison["columns"][1]
    assert column["source"]["alternative_id"] == re["alternative_id"]
    assert column["cost"]["totals"] == {"low_minor": 16_127_880, "high_minor": 31_332_275, "currency": "USD"}
    assert column["carbon"]["totals"] == {"low_kg": 9367, "high_kg": 17839}


def test_other_states_no_book_no_site():
    env = Env(book=False, site=False)
    env.ready_made("other_wall_assembly")
    env.ready_made("engineered_connections")
    env.comp.set_targets(env.pid, {"format": 1, "budget": {"currency": "USD", "amount_minor": 16_000_000}}, actor_id=ACTOR, now=T0)
    comparison = env.comp.compare(env.pid, actor_id=ACTOR, now=T0)
    for c in comparison["columns"]:
        assert c["cost"]["status"] == "partial" and c["cost"]["totals"] is None
        assert c["cost"]["missing"] == ["Subcontractors: enter an amount or mark it excluded", "Contingency: needs every other category priced or excluded"]
        s = c["structure"]
        assert (s["missing_information"], s["checked"], s["within_estimated_loads"], s["over_capacity"], s["over_capacity_flag"]) == (50, 58, 25, 33, True)
        assert c["targets"] == {"budget": {"status": "missing", "text": "Missing information"}}
    assert comparison["lowest_cost"] == {"result": "missing_information", "column": None, "over_capacity": None}


# --- 10. lowest (AC4-08) --------------------------------------------------------------------------------------------------------------------


@given(st.lists(st.one_of(st.none(), st.tuples(st.integers(0, 1000), st.integers(0, 1000)).map(lambda t: (min(t), max(t)))), min_size=0, max_size=4),
       st.lists(st.booleans(), min_size=4, max_size=4))
def test_lowest_property(ranges, flags):
    result = lowest(ranges, flags[: len(ranges)])
    if len(ranges) < 2:
        assert result is None
        return
    if any(r is None for r in ranges):
        assert result["result"] == "missing_information"
        return
    if result["result"] == "lowest":
        i = result["column"]
        assert all(ranges[i][1] < r[0] for j, r in enumerate(ranges) if j != i)
        assert result["over_capacity"] == flags[i]  # always beside a flagged lowest column
    else:
        assert result["result"] == "ranges_overlap"
        assert not any(all(ranges[i][1] < r[0] for j, r in enumerate(ranges) if j != i) for i in range(len(ranges)))


# --- 11. targets (AC4-10) -------------------------------------------------------------------------------------------------------------------


def test_targets_validation():
    for body, expected in (
        ([], ("", codes.WRONG_TYPE)),
        ({}, ("format", codes.MISSING_FIELD)),
        ({"format": 2}, ("format", codes.INVALID_ENUM)),
        ({"format": 1, "x": 1}, ("x", codes.UNKNOWN_FIELD)),
        ({"format": 1, "budget": {"currency": "USD"}}, ("budget.amount_minor", codes.MISSING_FIELD)),
        ({"format": 1, "budget": {"currency": "USD", "amount_minor": 1.5}}, ("budget.amount_minor", codes.WRONG_TYPE)),
        ({"format": 1, "carbon_kg": "1"}, ("carbon_kg", codes.WRONG_TYPE)),
        ({"format": 1, "wall_u_value_w_m2_k": True}, ("wall_u_value_w_m2_k", codes.WRONG_TYPE)),
        ({"format": 1, "budget": {"currency": "USD", "amount_minor": 0}}, ("budget.amount_minor", codes.OUT_OF_RANGE)),
        ({"format": 1, "budget": {"currency": "USD", "amount_minor": 2**53}}, ("budget.amount_minor", codes.OUT_OF_RANGE)),
        ({"format": 1, "carbon_kg": 0}, ("carbon_kg", codes.OUT_OF_RANGE)),
        ({"format": 1, "wall_u_value_w_m2_k": 0}, ("wall_u_value_w_m2_k", codes.OUT_OF_RANGE)),
        ({"format": 1, "wall_u_value_w_m2_k": 10.5}, ("wall_u_value_w_m2_k", codes.OUT_OF_RANGE)),
        ({"format": 1, "budget": {"currency": "EUR", "amount_minor": 1}}, ("budget.currency", codes.UNSUPPORTED_VALUE)),
    ):
        with pytest.raises(CommandRejected) as exc:
            parse_targets(body)
        assert rejected_detail(exc) == [expected], body
    assert parse_targets({"format": 1, "wall_u_value_w_m2_k": 10}) == {"format": 1, "budget": None, "carbon_kg": None, "wall_u_value_w_m2_k": 10}


def test_targets_stale_nothing():
    env = Env(book=False, site=False)
    env.svc.artifacts.get_artifact(env.pid, "preliminary_estimate", now=T0)
    manifest = env.svc.artifacts.manifest(env.pid)
    before = env.counts()[:3]
    env.comp.set_targets(env.pid, {"format": 1, "carbon_kg": 1}, actor_id=ACTOR, now=T0)
    assert env.counts()[:3] == before and env.svc.artifacts.manifest(env.pid) == manifest


def test_target_words_at_each_boundary():
    def cost(low, high):
        return {"status": "complete", "totals": {"low_minor": low, "high_minor": high}}

    carbon = {"status": "none", "totals": None}
    heat = {"u_value_w_m2_k": 0.2}
    t = {"budget": {"amount_minor": 100}, "carbon_kg": 5, "wall_u_value_w_m2_k": 0.2}
    assert compare_targets(t, cost(50, 100), carbon, heat)["budget"]["status"] == "within"  # high = target
    assert compare_targets(t, cost(100, 150), carbon, heat)["budget"]["status"] == "straddles"  # low = target
    assert compare_targets(t, cost(101, 150), carbon, heat)["budget"]["status"] == "over"
    assert compare_targets(t, cost(1, 2), carbon, heat)["carbon"]["status"] == "missing"
    assert compare_targets(t, cost(1, 2), carbon, heat)["wall_heat_loss"]["status"] == "within"  # U = target
    assert compare_targets(t, cost(1, 2), carbon, {"u_value_w_m2_k": 0.21})["wall_heat_loss"]["status"] == "over"
    assert compare_targets({"budget": None, "carbon_kg": None, "wall_u_value_w_m2_k": None}, cost(1, 2), carbon, heat) == {}


# --- 12. data readiness (AC4-12, D172) -------------------------------------------------------------------------------------------------


def test_data_readiness_on_the_test_data():
    env = Env()
    listed = env.ready.get(env.pid, now=T0)
    assert listed["items"] == []
    assert [(t["kind"], t["test_values"]) for t in listed["tables"]] == [("prices", True), ("carbon", True), ("design_values", True),
                                                                         ("dead_loads", True)]
    assert listed["site"]["set"] and listed["site"]["snow"]["test_values"] and listed["site"]["snow"]["provider"] == "standin"
    assert "latitude" not in json.dumps(listed)


def test_data_readiness_items_follow_the_artifacts():
    env = Env(book=False, site=False)
    listed = env.ready.get(env.pid, now=T0)
    estimate = env.svc.artifacts.get_artifact(env.pid, "preliminary_estimate", now=T0)["payload"]
    carbon = env.svc.artifacts.get_artifact(env.pid, "embodied_carbon", now=T0)["payload"]
    assert [i for i in listed["items"] if i["source"] == "cost"] == [
        {"source": "cost", "key": m["key"], "part": m["part"], "category": m["category"], "text": m["text"]} for m in estimate["missing"]]
    assert [i for i in listed["items"] if i["source"] == "carbon"] == [
        {"source": "carbon", "key": m["key"], "part": m["part"], "text": m["text"]} for m in carbon["missing"]]
    checks = [i for i in listed["items"] if i["source"] == "checks"]
    assert len(checks) == 1 and checks[0]["text"].startswith("No site set:") and checks[0]["members"] == 50
    assert listed["site"] == {"set": False, "snow": None, "elevation": None}
    # an override removes an item: excluding subcontractors
    env.svc.set_price_book(env.pid, BOOK, actor_id=ACTOR, now=T0)
    again = env.ready.get(env.pid, now=T0)
    assert not any(i["source"] == "cost" for i in again["items"])


def readiness_text(listed: dict) -> str:
    keep = {k: listed[k] for k in ("tables", "site", "items")}
    return json.dumps(keep, indent=1, ensure_ascii=False) + "\n"


def test_data_readiness_fixture_on_the_real_tables():
    """D172: the list for a new Reference House 001 on the real tables, no books, no site. A change is a reviewed diff;
    regenerate with HOMEDESIGN_UPDATE_GOLDEN=1."""
    env = Env(tables="real", book=False, site=False)
    text = readiness_text(env.ready.get(env.pid, now=T0))
    if os.environ.get("HOMEDESIGN_UPDATE_GOLDEN") == "1":
        READINESS_FIXTURE.write_text(text, encoding="utf-8")
    assert text == READINESS_FIXTURE.read_text(encoding="utf-8")


# --- 13. the AI (AC4-11) ------------------------------------------------------------------------------------------------------------------


def test_the_prompt_forbids_savings_claims():
    from homedesign.ai.adapters.anthropic import PROMPT_VERSION, prompt_text

    assert PROMPT_VERSION == 2
    assert ("Never say or imply that a change makes the design cheaper, lower in carbon, stronger, or within loads, or that it saves money or "
            "carbon.") in prompt_text()


def test_the_ai_imports_none_of_alternatives_targets_comparison_readiness():
    from test_ai import AI_DIR, imports_of

    found = {m for f in AI_DIR.rglob("*.py") for m in imports_of(f)}
    assert not {m for m in found if any(m.startswith(f"homedesign.project.{n}") for n in ("alternatives", "comparison", "readiness"))}
    assert not {m for m in found if m.startswith("homedesign.project")}


def test_the_context_holds_no_alternative_or_target():
    from homedesign.ai.context import build_context

    env = Env()
    env.ready_made("engineered_connections")
    env.comp.set_targets(env.pid, {"format": 1, "carbon_kg": 10_400}, actor_id=ACTOR, now=T0)
    context = build_context(env.head()).to_dict()
    plain = build_context(Env(book=False, site=False).head()).to_dict()
    assert json.dumps(context["project"], sort_keys=True).replace(env.pid, "P") != ""  # built from the head alone
    keys = set()

    def walk(value):
        if isinstance(value, dict):
            keys.update(value)
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)

    walk(context)
    assert not {k for k in keys if any(w in k.lower() for w in ("alternative_id", "target", "comparison", "carbon", "cost", "price"))}
    assert set(context) == set(plain)


# --- 15. time (vs-04.md §1; D063: measured and reported) -----------------------------------------------------------------------------------


def test_comparison_time_three_alternatives_of_twenty_steps(capsys):
    """The 20-step versions are stored directly: appending them one by one validates every earlier step each time, which
    is not what is measured here. The comparison runs every chain again with ``run_steps``, so they are still validated."""
    from homedesign.project.store import AlternativeVersionRow

    env = Env()
    opening = next(e for e in env.head().entities if e.kind == "Opening")
    for n in range(3):
        _, record = env.new(f"Chain {n}")
        steps = [{"type": "SetOpening", "args": {"opening_id": opening.id, "width_m": opening.width_m + 0.001 * (k + 1 + 20 * n),
                                                 "height_m": opening.height_m, "sill_height_m": opening.sill_height_m, "offset_m": opening.offset_m}}
                 for k in range(20)]
        with env.store.transaction() as tx:
            tx.insert_alternative_version(AlternativeVersionRow(record["alternative_id"], 2, steps, "appended", cid(), "h", ACTOR, T0))
    started = time.perf_counter()
    comparison = env.comp.compare(env.pid, actor_id=ACTOR, now=T0)
    elapsed = time.perf_counter() - started
    assert len(comparison["columns"]) == 4 and all(c["changes"]["step_count"] == 20 and not c["changes"]["is_noop"] for c in comparison["columns"][1:])
    with capsys.disabled():
        print(f"\nALT-001 §16 item 15: comparison of Reference House 001 with three alternatives of 20 SetOpening steps: {elapsed:.2f} s")


# --- owner-only, through the routes (D050) ----------------------------------------------------------------------------------------------------


def test_another_projects_alternative_is_not_found():
    env = Env(book=False, site=False)
    _, record = env.new()
    other = create(env.svc, actor=ACTOR_B).project_id
    with pytest.raises(NotFound):
        env.alts.get(other, record["alternative_id"])
    with pytest.raises(NotFound):
        env.alts.discard(other, record["alternative_id"], {}, actor_id=ACTOR_B, now=T0)
