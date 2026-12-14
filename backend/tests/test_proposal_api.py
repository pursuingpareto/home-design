"""API-002 §14 items 2–17: proposal routes end to end, against the in-memory and PostgreSQL stores.

Every response is validated against the committed OpenAPI document by ``api_support.Api`` (item 17).
The engine is the scripted engine (ai-proposals.md §4.1) or a fake; CI never needs a key.
"""

from __future__ import annotations

import json
import logging
import threading
import uuid
from typing import Any

import psycopg
import pytest

from api_support import Api, Clock, OPENAPI, TOKENS, conforms
from homedesign.ai.decide import decide
from homedesign.ai.engine import EngineIdentity, EngineReply, EngineUnavailable, ThreadEntry
from homedesign.ai.limits import SlidingWindowLimiter
from homedesign.ai.scripted import ScriptedEngine
from homedesign.ai.settings import AiConfigError, AiSettings
from homedesign.api.app import create_app
from homedesign.api.settings import Settings
from homedesign.model.canonical import fingerprint
from homedesign.model.commands import mint
from homedesign.model.jcs import canonical_json
from homedesign.project import CommandRejected, MemoryStore
from homedesign.project.timefmt import format_timestamp
from test_project import ACTOR, ACTOR_B, KEY, T0, cid

SCRIPT = {
    "window": "Move the first window 10 cm",
    "infill": "Switch to stud infill and make it 40 feet wide",
    "posts": "Use 10x10 posts",
    "invalid": "Make it 90 feet wide",
    "repair": "Make it 90 feet wide, or as wide as allowed",
    "partial": "Add a window and a bathroom",
    "no_change": "Add a bathroom",
}
AT0 = format_timestamp(T0)
WARNING_CODES = ["PRELIMINARY_UNVERIFIED", "AI_GENERATED_UNVERIFIED"]
FAKE = EngineIdentity("fake", "fake-1")
SUMMARY_KEYS = {"proposal_id", "thread_id", "follows_proposal_id", "thread_position", "request_text", "outcome", "status", "superseded_reason",
                "superseded_by", "revision_id", "alternative_id", "step_count", "engine", "base_revision_id", "created_at", "closed_at"}


# --- engines and limiters ---------------------------------------------------------------------------------


class Recording:
    """Wraps an engine (the scripted one by default): records each request; ``before`` runs first."""

    def __init__(self, inner: Any = None, before: Any = None) -> None:
        self.inner = inner or ScriptedEngine()
        self.identity = self.inner.identity
        self.requests: list[Any] = []
        self.before = before

    def propose(self, request, *, deadline):
        self.requests.append(request)
        if self.before is not None:
            self.before(request)
        return self.inner.propose(request, deadline=deadline)


class Replying:
    """Always the same reply (no steps: ``no_change`` at once, without running steps)."""

    identity = FAKE

    def __init__(self, steps: list[Any] | None = None, explanation: str = "ok", reason: str | None = "nothing to change") -> None:
        self.steps, self.explanation, self.reason = steps or [], explanation, None if steps else reason

    def propose(self, request, *, deadline):
        return EngineReply(explanation=self.explanation, steps=self.steps, unsupported=None, no_change_reason=self.reason)


class Raising:
    identity = FAKE

    def __init__(self, message: str = "provider said 500", times: int = 10**9) -> None:
        self.message, self.times, self.calls = message, times, 0

    def propose(self, request, *, deadline):
        self.calls += 1
        if self.calls <= self.times:
            raise EngineUnavailable(self.message)
        return ScriptedEngine().propose(request, deadline=deadline)


class CountingLimiter(SlidingWindowLimiter):
    def __init__(self, requests_per_hour: int = 1000) -> None:
        super().__init__(requests_per_hour)
        self.acquired: list[str] = []

    def acquire(self, actor_id: str) -> None:
        super().acquire(actor_id)
        self.acquired.append(actor_id)


BUILD = object()  # build the engine from the settings, as the application does


def make(store, engine: Any = None, *, limiter=None, ai_settings=None, project_id_factory=None, default_engine=True) -> Api:
    clock = Clock()
    settings = Settings(preview_key=KEY, store="memory", dev_tokens=TOKENS)
    if engine is None and default_engine:
        engine = Recording()
    extra: dict[str, Any] = {} if engine is BUILD else {"ai_engine": engine}
    if project_id_factory:
        extra["project_id_factory"] = project_id_factory
    app = create_app(settings, store=store, clock=clock, ai_settings=ai_settings or AiSettings(), ai_limiter=limiter or CountingLimiter(), **extra)
    api = Api(app, clock)
    api.engine = app.state.proposals.engine
    api.limiter = app.state.proposals.limiter
    api.store = store
    return api


def off(store) -> Api:
    """The application with the AI off (HOMEDESIGN_AI_ENGINE unset)."""
    return make(store, None, default_engine=False)


# --- calls ---------------------------------------------------------------------------------------------------

_UNSET = object()


def ask(api: Api, pid: str, text: str, *, key: str | None = None, follows: Any = _UNSET, token: str = "tok-a"):
    body: dict[str, Any] = {"request_key": key or cid(), "request_text": text}
    if follows is not _UNSET:
        body["follows_proposal_id"] = follows
    return api.post(f"/api/v1/projects/{pid}/proposals", body, token=token)


def created(api: Api, pid: str, text: str, **kw) -> dict[str, Any]:
    response = ask(api, pid, text, **kw)
    assert response.status_code == 201, response.json()
    return response.json()


def record(api: Api, pid: str, proposal_id: str) -> dict[str, Any]:
    response = api.get(f"/api/v1/projects/{pid}/proposals/{proposal_id}")
    assert response.status_code == 200, response.json()
    return response.json()


def reject(api: Api, pid: str, proposal_id: str, body: Any = None, **kw):
    return api.post(f"/api/v1/projects/{pid}/proposals/{proposal_id}/reject", {} if body is None else body, **kw)


def views(api: Api, pid: str, proposal_id: str, command_id: str | None, **kw):
    query = "" if command_id is None else f"?command_id={command_id}"
    return api.get(f"/api/v1/projects/{pid}/proposals/{proposal_id}/views{query}", **kw)


def listing(api: Api, pid: str, query: str = "", **kw):
    return api.get(f"/api/v1/projects/{pid}/proposals{query}", **kw)


def apply_command(api: Api, pid: str, proposal_id: str, command_id: str | None = None) -> dict[str, Any]:
    return api.command(pid, "ApplyProposal", {"proposal_id": proposal_id}, command_id=command_id)


def apply(api: Api, pid: str, proposal_id: str, command_id: str | None = None):
    command = apply_command(api, pid, proposal_id, command_id)
    preview = api.preview(pid, command)
    assert preview.status_code == 200, preview.json()
    committed = api.commit(pid, command, preview.json()["preview_token"])
    assert committed.status_code == 201, committed.json()
    return command, preview.json(), committed.json()


def routine(api: Api, pid: str) -> dict[str, Any]:
    response = api.commit(pid, api.routine(pid, n=len(api.get(f"/api/v1/projects/{pid}/revisions").json()["revisions"])))
    assert response.status_code == 201, response.json()
    return response.json()


def error(response, status: int, code: str) -> dict[str, Any]:
    assert response.status_code == status, response.json()
    body = response.json()["error"]
    assert body["code"] == code
    return body


def details(response) -> list[dict[str, Any]]:
    return response.json()["error"]["details"]


def artifact_count(store, pid: str) -> int:
    if isinstance(store, MemoryStore):
        return sum(1 for r in store.artifacts.values() if r.project_id == pid)
    with psycopg.connect(store.conninfo) as conn:
        return conn.execute("SELECT count(*) FROM artifacts WHERE project_id = %s", (pid,)).fetchone()[0]


def state(api: Api, pid: str) -> tuple:
    """Revisions, operations, head, and stored artifacts: what making or rejecting a proposal never changes."""
    return (len(api.service.list_revisions(pid)), len(api.service.list_operations(pid)), api.head(pid), artifact_count(api.store, pid))


def stored_event(api: Api, proposal_id: str):
    with api.store.transaction() as tx:
        return tx.get_proposal_event(proposal_id)


def proposal_count(api: Api, pid: str) -> int:
    with api.store.transaction() as tx:
        return len(tx.list_proposals(pid, 1000, None))


# --- 2. create (AC3-01) ----------------------------------------------------------------------------------------


def test_create_stores_each_outcome(store):
    api = make(store)
    pid = api.create()
    base_id = api.head(pid)
    base = api.service.get_revision(pid, base_id)
    before = state(api, pid)
    for name, outcome, attempts in (("window", "proposal", 0), ("partial", "proposal", 0), ("no_change", "no_change", 0),
                                    ("invalid", "invalid", 3), ("repair", "proposal", 1)):
        key = cid()
        response = ask(api, pid, SCRIPT[name], key=key)
        assert response.status_code == 201, response.json()
        body = response.json()
        proposal_id = mint("proposal", pid, ACTOR, key, None)
        expected = decide(base, SCRIPT[name], engine=ScriptedEngine(), actor_id=ACTOR, at=AT0,
                          check_id=mint("proposal-check", pid, ACTOR, proposal_id, None))
        assert {k: body[k] for k in expected.to_dict()} == json.loads(json.dumps(expected.to_dict()))  # decide's outcome, unchanged
        assert (body["outcome"], len(body["attempts"])) == (outcome, attempts)
        assert {k: body[k] for k in ("proposal_id", "project_id", "actor_id", "request_key", "base_revision_id", "request_text", "thread_id",
                                     "follows_proposal_id", "thread_position", "context_format", "requested_at", "created_at")} == {
            "proposal_id": proposal_id, "project_id": pid, "actor_id": ACTOR, "request_key": key, "base_revision_id": base_id,
            "request_text": SCRIPT[name], "thread_id": proposal_id, "follows_proposal_id": None, "thread_position": 1,
            "context_format": "ai-context-1", "requested_at": AT0, "created_at": AT0}
        assert (body["status"], body["superseded_reason"], body["superseded_by"], body["revision_id"], body["closed_at"]) == (
            "open" if outcome == "proposal" else None, None, None, None, None)
        assert [w["code"] for w in body["warnings"]] == WARNING_CODES and "replayed" not in body
        assert record(api, pid, proposal_id) == body
        with api.store.transaction() as tx:
            row = tx.get_proposal(pid, proposal_id)
        assert row.request_hash == fingerprint({"request_key": key, "request_text": SCRIPT[name], "follows_proposal_id": None})
        assert (row.engine, row.engine_version) == ("scripted", "scripted-1") and row.requested_at == row.created_at == T0
    assert record(api, pid, mint("proposal", pid, ACTOR, key, None))["outcome"] == "proposal"
    assert state(api, pid) == before  # AC3-01: no revision, head change, or artifact


def test_request_text_is_stored_exactly_as_sent(store):
    api = make(store, Replying())
    pid = api.create()
    text = "  Ünïcödé — 40′ wide, please\n\t"
    body = created(api, pid, text)
    assert body["request_text"] == record(api, pid, body["proposal_id"])["request_text"] == text


# --- 3. retries (D109) -----------------------------------------------------------------------------------------


def test_a_retry_returns_the_stored_record(store):
    api = make(store)
    pid = api.create()
    key = cid()
    first = created(api, pid, SCRIPT["window"], key=key)
    calls, counted = len(api.engine.requests), len(api.limiter.acquired)
    api.clock.now = T0.replace(hour=13)
    again = ask(api, pid, SCRIPT["window"], key=key)
    assert again.status_code == 200 and again.json() == first | {"replayed": True}
    assert ask(api, pid, SCRIPT["window"], key=key, follows=None).status_code == 200  # an explicit null is the same body
    assert (len(api.engine.requests), len(api.limiter.acquired)) == (calls, counted)  # no engine call, not counted
    conflict = error(ask(api, pid, SCRIPT["posts"], key=key), 409, "IDEMPOTENCY_CONFLICT")
    assert conflict["details"] == []
    assert proposal_count(api, pid) == 1


def test_a_refused_request_does_not_reserve_its_key(store):
    api = make(store, Raising(times=1))
    pid = api.create()
    key = cid()
    error(ask(api, pid, SCRIPT["window"], key=key), 503, "AI_UNAVAILABLE")
    assert proposal_count(api, pid) == 0
    assert ask(api, pid, SCRIPT["window"], key=key).status_code == 201


def test_concurrent_requests_with_one_key_store_one_record(store):
    barrier = threading.Barrier(2, timeout=30)
    api = make(store, Recording(Replying(), before=lambda request: barrier.wait()))
    pid = api.create()
    key = cid()
    results: list[tuple[int, dict]] = []

    def run():
        results.append(api.app.state.proposals.create(pid, {"request_key": key, "request_text": "x"}, actor_id=ACTOR, clock=api.clock))

    threads = [threading.Thread(target=run) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert sorted(status for status, _ in results) == [200, 201]
    assert len({body["proposal_id"] for _, body in results}) == 1
    assert len(api.engine.requests) == 2 and len(api.limiter.acquired) == 2  # both reached the engine (D104)
    assert proposal_count(api, pid) == 1


# --- 4. IDs (D041) -----------------------------------------------------------------------------------------------

PID = "0d0d0d0d-0d0d-4d0d-8d0d-0d0d0d0d0d0d"
DUPLICATE_SECTIONS = [{"type": "AddSection", "args": {"nominal_label": "x", "actual_width_m": 0.2, "actual_depth_m": 0.2}}] * 2


def test_ids_are_the_same_across_stores_and_runs(pg_url):
    from homedesign.project.postgres import PostgresStore

    key = "0e0e0e0e-0e0e-4e0e-8e0e-0e0e0e0e0e0e"
    bodies = []
    for store in (MemoryStore(), PostgresStore(pg_url), MemoryStore()):
        api = make(store, Replying(DUPLICATE_SECTIONS), project_id_factory=lambda: PID)
        made = api.post("/api/v1/projects", {"command_id": "0f0f0f0f-0f0f-4f0f-8f0f-0f0f0f0f0f0f", "type": "CreateReferenceProject", "args": {}})
        assert made.status_code == 201
        bodies.append(created(api, PID, "Add two sections", key=key))
    assert bodies[0] == bodies[1] == bodies[2]
    body = bodies[0]
    assert body["proposal_id"] == mint("proposal", PID, ACTOR, key, None) and body["outcome"] == "invalid"
    base = api.service.get_revision(PID, body["base_revision_id"])
    check_id = mint("proposal-check", PID, ACTOR, body["proposal_id"], None)
    same = decide(base, "Add two sections", engine=Replying(DUPLICATE_SECTIONS), actor_id=ACTOR, at=AT0, check_id=check_id)
    other = decide(base, "Add two sections", engine=Replying(DUPLICATE_SECTIONS), actor_id=ACTOR, at=AT0, check_id=str(uuid.uuid4()))
    assert body["attempts"] == json.loads(json.dumps(list(same.attempts))) != json.loads(json.dumps(list(other.attempts)))


# --- 5. follow-ups (D110) ----------------------------------------------------------------------------------------


def entry(body: dict[str, Any]) -> ThreadEntry:
    return ThreadEntry(body["request_text"], body["outcome"], body["explanation"], body["steps"], body["unsupported"], body["no_change_reason"])


def test_a_follow_up_sees_its_thread_and_supersedes(store):
    api = make(store)
    pid = api.create()
    created(api, pid, SCRIPT["no_change"])  # another thread
    first = created(api, pid, SCRIPT["window"])
    second = created(api, pid, SCRIPT["posts"], follows=first["proposal_id"])
    assert api.engine.requests[-1].thread == (entry(first),)
    assert (second["thread_id"], second["follows_proposal_id"], second["thread_position"]) == (first["proposal_id"], first["proposal_id"], 2)
    assert second["base_revision_id"] == first["base_revision_id"] and second["status"] == "open"
    closed = record(api, pid, first["proposal_id"])
    assert (closed["status"], closed["superseded_reason"], closed["superseded_by"], closed["closed_at"]) == (
        "superseded", "follow_up", second["proposal_id"], AT0)
    third = created(api, pid, SCRIPT["no_change"], follows=second["proposal_id"])
    assert api.engine.requests[-1].thread == (entry(first), entry(second))  # oldest first, nothing from other threads
    assert third["thread_position"] == 3 and record(api, pid, second["proposal_id"])["superseded_by"] == third["proposal_id"]

    earlier = ask(api, pid, SCRIPT["no_change"], follows=first["proposal_id"])
    error(earlier, 422, "VALIDATION_FAILED")
    assert details(earlier) == [{"path": "follows_proposal_id", "code": "PROPOSAL_NOT_LATEST", "value": first["proposal_id"]}]
    other_project = api.create()
    foreign = created(api, other_project, SCRIPT["no_change"])
    for follows in (str(uuid.uuid4()), foreign["proposal_id"]):
        response = ask(api, pid, SCRIPT["no_change"], follows=follows)
        error(response, 422, "VALIDATION_FAILED")
        assert details(response) == [{"path": "follows_proposal_id", "code": "DANGLING_REFERENCE", "value": follows}]


@pytest.mark.parametrize("kind", ["applied", "rejected", "invalid", "no_change", "head_moved"])
def test_any_latest_proposal_can_be_followed(store, kind):
    api = make(store)
    pid = api.create()
    followed = created(api, pid, SCRIPT[kind if kind in ("invalid", "no_change") else "window"])
    if kind == "applied":
        apply(api, pid, followed["proposal_id"])
    elif kind == "rejected":
        assert reject(api, pid, followed["proposal_id"]).status_code == 200
    elif kind == "head_moved":
        routine(api, pid)
    before = record(api, pid, followed["proposal_id"])
    follow_up = created(api, pid, SCRIPT["no_change"], follows=followed["proposal_id"])
    assert follow_up["base_revision_id"] == api.head(pid)  # the engine works on the current head
    after = record(api, pid, followed["proposal_id"])
    if kind == "head_moved":  # it had no event: the follow-up's event closes it
        assert (before["superseded_reason"], after["status"], after["superseded_reason"], after["superseded_by"]) == (
            "head_moved", "superseded", "follow_up", follow_up["proposal_id"])
    else:
        assert after == before  # applied and rejected keep their status; no_change and invalid have none
        assert after["status"] == {"applied": "applied", "rejected": "rejected"}.get(kind)


def test_concurrent_follow_ups_store_one(store):
    barrier = threading.Barrier(2, timeout=30)
    api = make(store, Recording(Replying(), before=lambda request: request.thread and barrier.wait()))
    pid = api.create()
    first = created(api, pid, "x")
    outcomes: list[Any] = []

    def run():
        try:
            outcomes.append(api.app.state.proposals.create(pid, {"request_key": cid(), "request_text": "y", "follows_proposal_id": first["proposal_id"]},
                                                           actor_id=ACTOR, clock=api.clock))
        except CommandRejected as exc:
            outcomes.append(exc.result.issues[0].code)

    threads = [threading.Thread(target=run) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert sorted(map(str, (o if isinstance(o, str) else o[0] for o in outcomes))) == ["201", "PROPOSAL_NOT_LATEST"]
    assert proposal_count(api, pid) == 2


def test_a_thread_holds_ten(store):
    api = make(store, Recording(Replying()))
    pid = api.create()
    latest = created(api, pid, "r1")
    for k in range(2, 11):
        latest = created(api, pid, f"r{k}", follows=latest["proposal_id"])
    assert latest["thread_position"] == 10
    calls, counted = len(api.engine.requests), len(api.limiter.acquired)
    response = ask(api, pid, "r11", follows=latest["proposal_id"])
    error(response, 422, "VALIDATION_FAILED")
    assert details(response) == [{"path": "follows_proposal_id", "code": "PAYLOAD_LIMIT_EXCEEDED", "value": 10}]
    assert (len(api.engine.requests), len(api.limiter.acquired)) == (calls, counted)  # refused before the engine, not counted
    assert created(api, pid, "a new request")["thread_position"] == 1


# --- 6. status (§5.1) --------------------------------------------------------------------------------------------


def test_status_after_the_head_moves(store):
    api = make(store)
    pid = api.create()
    base = api.head(pid)
    by_edit = created(api, pid, SCRIPT["window"])
    routine(api, pid)
    assert (record(api, pid, by_edit["proposal_id"])["status"], record(api, pid, by_edit["proposal_id"])["superseded_reason"]) == ("superseded", "head_moved")
    by_undo = created(api, pid, SCRIPT["window"])
    assert by_undo["status"] == "open"
    undo = api.command(pid, "UndoToRevision", {"target_revision_id": base})
    assert api.preview_commit(pid, undo).status_code == 201
    for proposal in (by_edit, by_undo):  # the head only moves forward: an undo never reopens a proposal
        assert record(api, pid, proposal["proposal_id"])["superseded_reason"] == "head_moved"
    summaries = {s["proposal_id"]: s for s in listing(api, pid).json()["proposals"]}
    assert summaries[by_undo["proposal_id"]]["status"] == "superseded" and summaries[by_undo["proposal_id"]]["closed_at"] is None


def test_a_head_move_during_decide(store):
    def edit(request):
        project = api.service.get_project(pid)
        command = {"command_id": cid(), "project_id": pid, "base_revision_id": project["head_revision_id"], "type": "AddSection",
                   "args": {"nominal_label": f"during-{cid()[:8]}", "actual_width_m": 0.1, "actual_depth_m": 0.2}}
        api.service.commit(pid, command, actor_id=ACTOR, now=T0)

    api = make(store, Recording(before=edit))
    pid = api.create()
    base = api.head(pid)
    body = created(api, pid, SCRIPT["window"])
    assert body["base_revision_id"] == base != api.head(pid)
    assert (body["status"], body["superseded_reason"]) == ("superseded", "head_moved")  # born stale
    error(api.preview(pid, apply_command(api, pid, body["proposal_id"])), 409, "REVISION_CONFLICT")


# --- 7. apply (AC3-03, AC3-06) ----------------------------------------------------------------------------------


def test_apply_a_stored_proposal(store):
    api = make(store)
    pid = api.create()
    base = api.head(pid)
    body = created(api, pid, SCRIPT["posts"])
    command, preview, committed = apply(api, pid, body["proposal_id"])
    assert preview["revision_id"] == committed["revision_id"] and committed["parent_revision_id"] == base
    applied = record(api, pid, body["proposal_id"])
    assert (applied["status"], applied["revision_id"], applied["closed_at"]) == ("applied", committed["revision_id"], AT0)
    event = stored_event(api, body["proposal_id"])
    assert (event.kind, event.revision_id, event.operation_id, event.actor_id) == ("applied", committed["revision_id"], committed["operation_id"], ACTOR)
    operations = api.service.list_operations(pid)
    assert (operations[-1].command_type, operations[-1].result, operations[-1].proposal_id) == ("ApplyProposal", "committed", body["proposal_id"])
    history = api.get(f"/api/v1/projects/{pid}/revisions").json()["revisions"]
    assert [r["proposal_id"] for r in history] == [None, body["proposal_id"]] and len(history) == 2

    again = api.preview(pid, apply_command(api, pid, body["proposal_id"]))
    error(again, 422, "VALIDATION_FAILED")
    assert details(again) == [{"path": "args.proposal_id", "code": "PROPOSAL_NOT_OPEN", "value": body["proposal_id"]}]
    second_commit = api.commit(pid, apply_command(api, pid, body["proposal_id"]))
    error(second_commit, 422, "VALIDATION_FAILED")
    assert api.service.list_operations(pid)[-1].proposal_id == body["proposal_id"]  # a rejected attempt names it too

    stale = created(api, pid, SCRIPT["window"])
    routine(api, pid)
    error(api.commit(pid, apply_command(api, pid, stale["proposal_id"])), 409, "REVISION_CONFLICT")
    last = api.service.list_operations(pid)[-1]
    assert (last.result, last.rejection_code, last.proposal_id) == ("rejected", "REVISION_CONFLICT", stale["proposal_id"])

    unknown = str(uuid.uuid4())
    response = api.commit(pid, apply_command(api, pid, unknown))
    assert details(response) == [{"path": "args.proposal_id", "code": "DANGLING_REFERENCE", "value": unknown}]
    last = api.service.list_operations(pid)[-1]
    assert (last.result, last.proposal_id, last.command["args"]["proposal_id"]) == ("rejected", None, unknown)
    assert api.commit(pid, command).json()["replayed"] is True  # an idempotent retry still replays


# --- 8. reject (AC3-03) -------------------------------------------------------------------------------------------


def test_reject_an_open_proposal(store):
    api = make(store)
    pid = api.create()
    body = created(api, pid, SCRIPT["window"])
    before = state(api, pid)
    api.clock.now = T0.replace(hour=14)
    response = reject(api, pid, body["proposal_id"])
    assert response.status_code == 200
    rejected = response.json()
    assert (rejected["status"], rejected["closed_at"]) == ("rejected", format_timestamp(api.clock.now))
    assert rejected == record(api, pid, body["proposal_id"]) == body | {"status": "rejected", "closed_at": rejected["closed_at"]}
    assert state(api, pid) == before  # no revision, head, operation, or artifact
    assert reject(api, pid, body["proposal_id"]).json() == rejected  # a retried reject is harmless
    assert stored_event(api, body["proposal_id"]).actor_id == ACTOR
    error(api.preview(pid, apply_command(api, pid, body["proposal_id"])), 422, "VALIDATION_FAILED")
    for bad, expected in (({"why": "no"}, [{"path": "why", "code": "UNKNOWN_FIELD"}]), ([], [{"path": "", "code": "WRONG_TYPE"}])):
        response = reject(api, pid, body["proposal_id"], bad)
        error(response, 422, "VALIDATION_FAILED")
        assert details(response) == expected


@pytest.mark.parametrize("kind, value", [("applied", "applied"), ("follow_up", "superseded"), ("head_moved", "superseded"),
                                         ("no_change", "no_change"), ("invalid", "invalid")])
def test_only_open_proposals_can_be_rejected(store, kind, value):
    api = make(store)
    pid = api.create()
    body = created(api, pid, SCRIPT[kind if kind in ("no_change", "invalid") else "window"])
    if kind == "applied":
        apply(api, pid, body["proposal_id"])
    elif kind == "follow_up":
        created(api, pid, SCRIPT["no_change"], follows=body["proposal_id"])
    elif kind == "head_moved":
        routine(api, pid)
    before = record(api, pid, body["proposal_id"])
    response = reject(api, pid, body["proposal_id"])
    error(response, 422, "VALIDATION_FAILED")
    assert details(response) == [{"path": "", "code": "PROPOSAL_NOT_OPEN", "value": value}]
    assert record(api, pid, body["proposal_id"]) == before


def test_concurrent_reject_and_apply_leave_one_event(store):
    api = make(store)
    pid = api.create()
    body = created(api, pid, SCRIPT["window"])
    command = apply_command(api, pid, body["proposal_id"])
    token = api.preview(pid, command).json()["preview_token"]
    barrier = threading.Barrier(2, timeout=30)
    results: dict[str, Any] = {}

    def commit():
        barrier.wait()
        try:
            results["commit"] = api.service.commit(pid, command, token, actor_id=ACTOR, now=T0).http_status
        except CommandRejected as exc:
            results["commit"] = exc.result.issues[0].code

    def rejecting():
        barrier.wait()
        try:
            results["reject"] = api.app.state.proposals.reject(pid, body["proposal_id"], {}, actor_id=ACTOR, now=T0)["status"]
        except CommandRejected as exc:
            results["reject"] = exc.result.issues[0].code

    threads = [threading.Thread(target=commit), threading.Thread(target=rejecting)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    event = stored_event(api, body["proposal_id"])
    if event.kind == "applied":
        assert results == {"commit": 201, "reject": "PROPOSAL_NOT_OPEN"}
    else:
        assert results == {"commit": "PROPOSAL_NOT_OPEN", "reject": "rejected"} and event.kind == "rejected"
    assert record(api, pid, body["proposal_id"])["status"] == event.kind


# --- 9. undo (AC3-05) -------------------------------------------------------------------------------------------


def content(snapshot: dict[str, Any]) -> bytes:
    return canonical_json({"building": snapshot["building"], "entities": sorted(snapshot["entities"], key=lambda e: e["id"])})


def test_undo_after_applying(store):
    api = make(store)
    pid = api.create()
    base = api.head(pid)
    body = created(api, pid, SCRIPT["infill"])
    apply(api, pid, body["proposal_id"])
    later = created(api, pid, SCRIPT["window"])
    assert later["status"] == "open"
    undo = api.command(pid, "UndoToRevision", {"target_revision_id": base})
    result = api.preview_commit(pid, undo).json()
    assert content(api.snapshot(pid, result["revision_id"])) == content(api.snapshot(pid, base))
    assert record(api, pid, body["proposal_id"])["status"] == "applied"
    assert record(api, pid, later["proposal_id"])["superseded_reason"] == "head_moved"


# --- 10. candidate views (AC3-04, D094) --------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["window", "posts", "infill"])
def test_views_are_the_committed_artifacts(store, name):
    api = make(store)
    pid = api.create()
    body = created(api, pid, SCRIPT[name])
    command = apply_command(api, pid, body["proposal_id"])
    preview = api.preview(pid, command).json()
    stored = artifact_count(api.store, pid)
    response = views(api, pid, body["proposal_id"], command["command_id"])
    assert response.status_code == 200
    seen = response.json()
    conforms("ProposalViews", seen)
    assert (seen["proposal_id"], seen["base_revision_id"], seen["revision_id"]) == (body["proposal_id"], body["base_revision_id"], preview["revision_id"])
    for kind in ("plan2d", "mesh3d"):
        envelope = seen[kind]
        assert (envelope["artifact_type"], envelope["status"], envelope["head"], envelope["source_revision_id"], envelope["generated_at"]) == (
            kind, "CURRENT", False, preview["revision_id"], AT0)
        assert envelope["warnings"][0]["code"] == "PRELIMINARY_UNVERIFIED"
    assert artifact_count(api.store, pid) == stored  # nothing is stored (D094)

    committed = api.commit(pid, command, preview["preview_token"]).json()
    again = views(api, pid, body["proposal_id"], command["command_id"]).json()  # an applied proposal can still be inspected
    assert again["revision_id"] == committed["revision_id"]
    for kind in ("plan2d", "mesh3d"):
        artifact = api.get(f"/api/v1/projects/{pid}/artifacts/{kind}?revision_id={committed['revision_id']}").json()
        assert canonical_json(seen[kind]["payload"]) == canonical_json(again[kind]["payload"]) == canonical_json(artifact["payload"])
        assert seen[kind]["input_fingerprint"] == artifact["input_fingerprint"]


def test_views_need_a_command_id_and_a_candidate(store):
    api = make(store)
    pid = api.create()
    body = created(api, pid, SCRIPT["no_change"])
    open_one = created(api, pid, SCRIPT["window"])
    for command_id, code in ((None, "MISSING_FIELD"), ("not-a-uuid", "INVALID_UUID"), ("AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA", "INVALID_UUID")):
        response = views(api, pid, open_one["proposal_id"], command_id)
        error(response, 422, "VALIDATION_FAILED")
        assert [(d["path"], d["code"]) for d in details(response)] == [("command_id", code)]
    error(views(api, pid, body["proposal_id"], cid()), 404, "NOT_FOUND")
    error(views(api, pid, str(uuid.uuid4()), cid()), 404, "NOT_FOUND")


# --- 11. list ----------------------------------------------------------------------------------------------------


def test_list_pages_newest_first(store):
    api = make(store, Replying())
    pid = api.create()
    ids = [created(api, pid, f"request {k}")["proposal_id"] for k in range(120)]
    newest = list(reversed(ids))
    first = listing(api, pid).json()
    assert [s["proposal_id"] for s in first["proposals"]] == newest[:50] and first["next_before"] == newest[49]
    assert all(set(s) == SUMMARY_KEYS for s in first["proposals"])  # no steps, explanation, or attempts
    second = listing(api, pid, f"?limit=50&before={first['next_before']}").json()
    third = listing(api, pid, f"?limit=50&before={second['next_before']}").json()
    assert [s["proposal_id"] for s in second["proposals"] + third["proposals"]] == newest[50:]
    assert third["next_before"] is None
    assert [s["proposal_id"] for s in listing(api, pid, "?limit=100").json()["proposals"]] == newest[:100]
    assert listing(api, pid, f"?limit=1&before={ids[0]}").json() == {"proposals": [], "next_before": None}
    for query, path, code in (("?limit=0", "limit", "OUT_OF_RANGE"), ("?limit=101", "limit", "OUT_OF_RANGE"), ("?limit=ten", "limit", "WRONG_TYPE"),
                              ("?limit=-1", "limit", "WRONG_TYPE"), ("?before=nope", "before", "INVALID_UUID"),
                              (f"?before={uuid.uuid4()}", "before", "DANGLING_REFERENCE")):
        response = listing(api, pid, query)
        error(response, 422, "VALIDATION_FAILED")
        assert [(d["path"], d["code"]) for d in details(response)] == [(path, code)]
    assert listing(api, api.create()).json() == {"proposals": [], "next_before": None}


# --- 12. errors (§11) -------------------------------------------------------------------------------------------


def test_no_engine_is_unavailable(store):
    api = off(store)
    pid = api.create()
    for text in ("Make it 40 feet wide", "x" * 2001):  # no engine is checked before the size bounds
        body = error(ask(api, pid, text), 503, "AI_UNAVAILABLE")
        assert (body["message"], body["details"]) == ("The AI is unavailable.", [])
    assert proposal_count(api, pid) == 0 and api.limiter.acquired == []


def test_a_failing_provider_is_unavailable(store):
    api = make(store, Raising("secret provider detail 7731"))
    pid = api.create()
    response = ask(api, pid, SCRIPT["window"])
    error(response, 503, "AI_UNAVAILABLE")
    assert "7731" not in response.text and proposal_count(api, pid) == 0


def test_a_passed_deadline_is_unavailable(store):
    monotonic = [1000.0]

    def slow(request):
        monotonic[0] += 61.0

    api = make(store, Recording(before=slow))
    api.app.state.proposals.monotonic = lambda: monotonic[0]
    pid = api.create()
    error(ask(api, pid, SCRIPT["window"]), 503, "AI_UNAVAILABLE")
    assert proposal_count(api, pid) == 0 and len(api.engine.requests) == 1


def test_the_limit_is_429_with_retry_after(store):
    api = make(store, Replying(), limiter=CountingLimiter(2))
    pid = api.create()
    created(api, pid, "one")
    created(api, pid, "two")
    response = ask(api, pid, "three")
    body = error(response, 429, "AI_RATE_LIMITED")
    assert body == {"code": "AI_RATE_LIMITED", "message": "The request limit is reached.", "details": [], "request_id": body["request_id"]}
    assert response.headers["Retry-After"].isdigit() and 1 <= int(response.headers["Retry-After"]) <= 3600
    assert proposal_count(api, pid) == 2


def test_request_body_errors(store):
    api = make(store, Replying())
    pid = api.create()
    path = f"/api/v1/projects/{pid}/proposals"
    cases = [
        ({"request_key": cid(), "request_text": "x" * 2001}, [{"path": "request_text", "code": "PAYLOAD_LIMIT_EXCEEDED", "value": 2001}]),
        ({"request_key": cid(), "request_text": ""}, [{"path": "request_text", "code": "EMPTY_TEXT"}]),
        ({"request_key": cid(), "request_text": " \n\t　"}, [{"path": "request_text", "code": "EMPTY_TEXT"}]),
        ({"request_text": "x"}, [{"path": "request_key", "code": "MISSING_FIELD"}]),
        ({"request_key": "nope", "request_text": 5, "extra": 1},
         [{"path": "extra", "code": "UNKNOWN_FIELD"}, {"path": "request_key", "code": "INVALID_UUID", "value": "nope"},
          {"path": "request_text", "code": "WRONG_TYPE", "value": 5}]),
        ({"request_key": cid(), "request_text": "x", "follows_proposal_id": 7}, [{"path": "follows_proposal_id", "code": "WRONG_TYPE", "value": 7}]),
        ({"request_key": cid(), "request_text": "x", "follows_proposal_id": "x"}, [{"path": "follows_proposal_id", "code": "INVALID_UUID", "value": "x"}]),
        ([], [{"path": "", "code": "WRONG_TYPE"}]),
    ]
    for body, expected in cases:
        response = api.post(path, body)
        error(response, 422, "VALIDATION_FAILED")
        assert details(response) == expected, body
    error(api.post(path, raw=b"{}", content_type="text/plain"), 415, "VALIDATION_FAILED")
    assert created(api, pid, "y" * 2000)["request_text"] == "y" * 2000
    assert proposal_count(api, pid) == 1 and len(api.limiter.acquired) == 1  # only the request that reached the engine


def test_unknown_proposals_and_projects_are_404(store):
    api = make(store, Replying())
    pid = api.create()
    for proposal_id in (str(uuid.uuid4()), "not-a-uuid"):
        error(api.get(f"/api/v1/projects/{pid}/proposals/{proposal_id}"), 404, "NOT_FOUND")
        error(reject(api, pid, proposal_id), 404, "NOT_FOUND")
    error(ask(api, str(uuid.uuid4()), "x"), 404, "NOT_FOUND")
    error(listing(api, "nope"), 404, "NOT_FOUND")


# --- 13. availability (D111) -------------------------------------------------------------------------------------


def test_stored_proposals_work_without_an_engine(store):
    on = make(store)
    pid = on.create()
    to_apply, to_reject = created(on, pid, SCRIPT["window"]), created(on, pid, SCRIPT["window"])
    api = off(store)  # the same store, the AI turned off
    assert api.get("/api/v1/ai").json()["available"] is False
    error(ask(api, pid, SCRIPT["window"]), 503, "AI_UNAVAILABLE")
    assert {s["proposal_id"] for s in listing(api, pid).json()["proposals"]} == {to_apply["proposal_id"], to_reject["proposal_id"]}
    assert record(api, pid, to_apply["proposal_id"])["status"] == "open"
    assert reject(api, pid, to_reject["proposal_id"]).json()["status"] == "rejected"
    command = apply_command(api, pid, to_apply["proposal_id"])
    assert views(api, pid, to_apply["proposal_id"], command["command_id"]).status_code == 200
    preview = api.preview(pid, command)
    assert api.commit(pid, command, preview.json()["preview_token"]).status_code == 201
    assert record(api, pid, to_apply["proposal_id"])["status"] == "applied"


def test_ai_status_per_engine():
    assert off(MemoryStore()).get("/api/v1/ai").json() == {"available": False, "engine": None, "provider": None, "model": None, "requests_per_hour": None}
    scripted = make(MemoryStore(), BUILD, ai_settings=AiSettings(engine="scripted", requests_per_hour=12))
    assert scripted.get("/api/v1/ai").json() == {"available": True, "engine": "scripted", "provider": None, "model": None, "requests_per_hour": 12}
    anthropic = make(MemoryStore(), BUILD, ai_settings=AiSettings(engine="anthropic", api_key="sk-ant-test-0042", model="claude-opus-5-5"))
    response = anthropic.get("/api/v1/ai")
    assert response.json() == {"available": True, "engine": "anthropic", "provider": "Anthropic", "model": "claude-opus-5-5", "requests_per_hour": 30}
    assert "0042" not in response.text
    error(scripted.get("/api/v1/ai", token=None), 401, "UNAUTHORIZED")


# --- 14. authorization (D050, AC3-08) -----------------------------------------------------------------------------


def test_other_actors_get_404_and_are_not_counted(store):
    api = make(store)
    pid = api.create()
    body = created(api, pid, SCRIPT["window"])
    calls, counted = len(api.engine.requests), list(api.limiter.acquired)
    prop = body["proposal_id"]
    for response in (
        ask(api, pid, SCRIPT["window"], token="tok-b"),
        listing(api, pid, token="tok-b"),
        api.get(f"/api/v1/projects/{pid}/proposals/{prop}", token="tok-b"),
        reject(api, pid, prop, token="tok-b"),
        views(api, pid, prop, cid(), token="tok-b"),
    ):
        error(response, 404, "NOT_FOUND")
    for response in (ask(api, pid, "x", token=None), listing(api, pid, token=None)):
        error(response, 401, "UNAUTHORIZED")
    assert (len(api.engine.requests), api.limiter.acquired) == (calls, counted) and ACTOR_B not in counted
    assert record(api, pid, prop)["status"] == "open"
    assert api.get("/api/v1/ai", token="tok-b").status_code == 200  # no project


# --- 15. start-up (§9.2) --------------------------------------------------------------------------------------


@pytest.mark.parametrize("env", [
    {"HOMEDESIGN_AI_ENGINE": "gpt"},
    {"HOMEDESIGN_AI_ENGINE": "anthropic"},
    {"HOMEDESIGN_AI_ENGINE": "scripted", "HOMEDESIGN_AI_REQUESTS_PER_HOUR": "0"},
    {"HOMEDESIGN_AI_ENGINE": "anthropic", "HOMEDESIGN_AI_REQUESTS_PER_HOUR": "many"},
])
def test_start_up_refuses_a_bad_ai_configuration(monkeypatch, env):
    for name in ("HOMEDESIGN_AI_ENGINE", "HOMEDESIGN_AI_MODEL", "HOMEDESIGN_AI_API_KEY", "HOMEDESIGN_AI_REQUESTS_PER_HOUR"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    if env.get("HOMEDESIGN_AI_REQUESTS_PER_HOUR") == "many":
        monkeypatch.setenv("HOMEDESIGN_AI_API_KEY", "sk-ant-secret-9931")
    with pytest.raises(AiConfigError) as refused:
        create_app(Settings(preview_key=KEY, store="memory", dev_tokens=TOKENS))
    assert "9931" not in str(refused.value)


def test_the_ai_is_off_unless_configured(monkeypatch):
    for name in ("HOMEDESIGN_AI_ENGINE", "HOMEDESIGN_AI_MODEL", "HOMEDESIGN_AI_API_KEY", "HOMEDESIGN_AI_REQUESTS_PER_HOUR"):
        monkeypatch.delenv(name, raising=False)
    app = create_app(Settings(preview_key=KEY, store="memory", dev_tokens=TOKENS))
    assert app.state.proposals.engine is None and app.state.ai_status["available"] is False
    monkeypatch.setenv("HOMEDESIGN_AI_ENGINE", "scripted")
    monkeypatch.setenv("HOMEDESIGN_AI_REQUESTS_PER_HOUR", "7")
    app = create_app(Settings(preview_key=KEY, store="memory", dev_tokens=TOKENS))
    assert app.state.proposals.engine.identity.engine == "scripted" and app.state.proposals.limiter.requests_per_hour == 7


# --- 16. no project content in logs (dependencies.md §9) -----------------------------------------------------------


def test_logs_carry_no_project_content(store, caplog):
    caplog.set_level(logging.DEBUG)
    steps = [{"type": "AddSection", "args": {"nominal_label": "LBLQ9", "actual_width_m": 0.2, "actual_depth_m": 0.2}}]
    api = make(store, Replying(steps, explanation="EXPLAINQ9"))
    pid = api.create()
    key = cid()
    body = created(api, pid, "TEXTQ9 please add a section", key=key)
    apply(api, pid, body["proposal_id"])
    failing = make(store, Raising("PROVIDERQ9"))
    error(ask(failing, pid, "TEXTQ9 again"), 503, "AI_UNAVAILABLE")
    messages = [r.getMessage() for r in caplog.records]
    assert any("proposal created" in m and body["proposal_id"] in m for m in messages)
    assert any(r.levelno == logging.WARNING and "proposal request unavailable" in r.getMessage() for r in caplog.records)
    for marker in ("TEXTQ9", "EXPLAINQ9", "LBLQ9", "PROVIDERQ9", key):
        assert not any(marker in m for m in messages), marker


# --- 17. OpenAPI ---------------------------------------------------------------------------------------------------


def test_routes_document_their_responses():
    paths = OPENAPI["paths"]
    create = paths["/api/v1/projects/{project_id}/proposals"]["post"]["responses"]
    assert {"200", "201", "401", "404", "409", "415", "422", "429", "503"} <= set(create)
    assert set(paths["/api/v1/projects/{project_id}/proposals"]) == {"get", "post"}
    for path in ("/api/v1/projects/{project_id}/proposals/{proposal_id}", "/api/v1/projects/{project_id}/proposals/{proposal_id}/views", "/api/v1/ai"):
        assert "200" in paths[path]["get"]["responses"]
    assert "200" in paths["/api/v1/projects/{project_id}/proposals/{proposal_id}/reject"]["post"]["responses"]
    assert "proposal_id" in OPENAPI["components"]["schemas"]["RevisionSummary"]["required"]
    step = OPENAPI["components"]["schemas"]["ProposalRecord"]["properties"]["steps"]["items"]
    assert "discriminator" in step or "oneOf" in step  # typed as ProposalStep, shared with MODEL-007
