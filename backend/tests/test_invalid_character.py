"""API-003 §10: text the store cannot hold (U+0000; D113, D114), on the in-memory and PostgreSQL stores.

Every HTTP test runs on both stores (the ``store`` fixture) and expects the same status from both.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import replace

import pytest

from api_support import FULL_PRICES, Api, book, make_api
from conftest import fresh_fixture
from homedesign.ai.decide import MALFORMED_REPLY
from homedesign.ai.engine import EngineReply, RawReply
from homedesign.model import codes
from homedesign.model.validation import text_problem, validate_bytes, validate_value
from homedesign.project import CommandRejected, MemoryStore, ProjectError
from homedesign.project.store import OperationRow, RevisionRow
from proposal_support import insert_record
from test_ai import Fake, reply, run
from test_project import ACTOR, T0, cid, create, envelope, service
from test_proposal_api import ask, make, proposal_count, record, state
from test_proposals import FT, step, width

NUL = "\u0000"
BAD_LABEL = f"a{NUL}b"


def add_section(api: Api, pid: str, label: str, **kw) -> dict:
    return api.command(pid, "AddSection", {"nominal_label": label, "actual_width_m": 0.1, "actual_depth_m": 0.2}, **kw)


def only_detail(response, status: int = 422) -> dict:
    assert response.status_code == status, response.json()
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_FAILED"
    assert len(error["details"]) == 1, error["details"]
    return error["details"][0]


def assert_invalid_character(response, path: str) -> None:
    detail = only_detail(response)
    assert (detail["path"], detail["code"]) == (path, codes.INVALID_CHARACTER)
    assert "value" not in detail and "related_paths" not in detail


def history(api: Api, pid: str) -> tuple:
    return (api.head(pid), len(api.service.list_revisions(pid)), len(api.service.list_operations(pid)))


# --- 1–3. commands --------------------------------------------------------------------------------------------


def test_commit_and_preview_refuse_u0000_in_a_label(store):
    api = make_api(store)
    pid = api.create()
    before = history(api, pid)
    command = add_section(api, pid, BAD_LABEL)
    assert_invalid_character(api.preview(pid, command), "args.nominal_label")
    assert_invalid_character(api.commit(pid, command), "command.args.nominal_label")
    assert history(api, pid) == before


def test_the_body_check_comes_before_stale_base_and_bad_width(store):
    """§3 rows 3–4: today 409 and 422 with an audit row (500 on PostgreSQL); now 422 and no audit row."""
    api = make_api(store)
    pid = api.create()
    stale = api.head(pid)
    assert api.commit(pid, api.routine(pid)).status_code == 201
    before = history(api, pid)
    stale_command = add_section(api, pid, BAD_LABEL, base=stale)
    assert_invalid_character(api.commit(pid, stale_command), "command.args.nominal_label")
    bad_width = add_section(api, pid, BAD_LABEL)
    bad_width["args"]["actual_width_m"] = -1
    assert_invalid_character(api.commit(pid, bad_width), "command.args.nominal_label")
    assert history(api, pid) == before  # no audit row: the service was never called
    # Without U+0000 the same commands are refused by the service as before, and audited.
    assert api.commit(pid, add_section(api, pid, "ok", base=stale)).status_code == 409
    assert len(api.service.list_operations(pid)) == before[2] + 1


def test_a_key_at_depth_is_reported_at_its_object(store):
    api = make_api(store)
    pid = api.create()
    before = history(api, pid)
    command = add_section(api, pid, "fine")
    command["args"][f"extra{NUL}"] = 1
    assert_invalid_character(api.commit(pid, command), "command.args")  # not UNKNOWN_FIELD
    assert_invalid_character(api.preview(pid, command), "args")
    nested = {"command": add_section(api, pid, "fine"), "preview_token": None}
    nested[NUL] = {"deeper": [1, {NUL: 2}]}
    detail = only_detail(api.call("POST", f"/api/v1/projects/{pid}/commands/commit", raw=json.dumps(nested).encode()))
    assert (detail["path"], detail["code"]) == ("", codes.INVALID_CHARACTER)  # the inner key is not visited
    assert history(api, pid) == before


# --- 4–5. price books and projects ----------------------------------------------------------------------------


@pytest.mark.parametrize("where", ["source", "geography", "row key", "object key"])
def test_price_book_text_with_u0000(store, where):
    api = make_api(store)
    pid = api.create()
    assert api.put(f"/api/v1/projects/{pid}/price-book", book(**FULL_PRICES)).status_code == 201
    current = api.get(f"/api/v1/projects/{pid}/price-book").json()
    sent = book(**FULL_PRICES)
    if where in ("source", "geography"):
        sent[where] = f"Quote{NUL}"
        path = where
    elif where == "row key":
        sent["rows"].append({"key": f"timber.UNUSED{NUL}.2x4", "unit": "m", "unit_price_minor": 100})
        path = f"rows[{len(sent['rows']) - 1}].key"
    else:
        sent["rows"][0][f"note{NUL}"] = "x"
        path = "rows[0]"
    assert_invalid_character(api.put(f"/api/v1/projects/{pid}/price-book", sent), path)
    assert api.get(f"/api/v1/projects/{pid}/price-book").json() == current


@pytest.mark.parametrize("field", ["command_id", "type", "args value", "args key"])
def test_create_project_refuses_u0000_anywhere(store, field):
    api = make_api(store)
    before = api.get("/api/v1/projects").json()["projects"]
    body = {"command_id": cid(), "type": "CreateReferenceProject", "args": {}}
    path = field
    if field == "command_id":
        body["command_id"] = body["command_id"][:-1] + NUL
    elif field == "type":
        body["type"] = f"CreateReferenceProject{NUL}"
    elif field == "args value":
        body["args"] = {"name": NUL}
        path = "args.name"
    else:
        body["args"] = {NUL: 1}
        path = "args"
    assert_invalid_character(api.post("/api/v1/projects", body), path)
    assert api.get("/api/v1/projects").json()["projects"] == before


# --- 6. the order of body checks ---------------------------------------------------------------------------------


def test_body_checks_keep_their_order(store):
    api = make_api(store)
    pid = api.create()
    url = f"/api/v1/projects/{pid}/commands/preview"
    command = add_section(api, pid, "x")
    text = json.dumps(command)
    # A duplicate key and U+0000: both reported, in path order.
    duplicate = text[:-1] + ', "type": "AddSection", "command_id": "a\\u0000"}'
    response = api.call("POST", url, raw=duplicate.encode())
    assert response.status_code == 422
    assert sorted((d["path"], d["code"]) for d in response.json()["error"]["details"]) == [
        ("command_id", codes.DUPLICATE_KEY), ("command_id", codes.INVALID_CHARACTER), ("type", codes.DUPLICATE_KEY)]
    # A lone surrogate and U+0000 in one string: one detail, the surrogate's.
    both = text.replace('"nominal_label": "x"', '"nominal_label": "\\ud800\\u0000"')
    detail = only_detail(api.call("POST", url, raw=both.encode()))
    assert (detail["path"], detail["code"]) == ("args.nominal_label", codes.MALFORMED_JSON)
    both_key = text.replace('"nominal_label": "x"', '"nominal_label": "x", "\\u0000\\udfff": 1')
    detail = only_detail(api.call("POST", url, raw=both_key.encode()))
    assert (detail["path"], detail["code"]) == ("args", codes.MALFORMED_JSON)
    # Not application/json: still 415, before the body is read.
    response = api.call("POST", url, raw=json.dumps(add_section(api, pid, BAD_LABEL)).encode(), content_type="text/plain")
    assert response.status_code == 415
    # Unauthenticated: still 401 first.
    assert api.call("POST", url, token=None, raw=json.dumps(add_section(api, pid, BAD_LABEL)).encode()).status_code == 401


# --- 7. proposals ----------------------------------------------------------------------------------------------------


def test_proposal_request_text_with_u0000_does_nothing(store):
    api = make(store)
    pid = api.create()
    before = state(api, pid)
    assert_invalid_character(ask(api, pid, f"Make it wider{NUL}"), "request_text")
    assert api.engine.requests == []  # no engine call
    assert api.limiter.acquired == []  # D104: not counted
    assert proposal_count(api, pid) == 0  # D112: no record
    assert state(api, pid) == before


# --- 8. snapshots and candidates ---------------------------------------------------------------------------------


def test_snapshot_with_u0000_is_invalid_at_stage_1():
    doc = fresh_fixture()
    section = next(e for e in doc["entities"] if e["kind"] == "Section")
    section["nominal_label"] = BAD_LABEL
    for result in (validate_value(doc), validate_bytes(json.dumps(doc).encode())):
        assert not result.valid and result.code == "VALIDATION_FAILED"
        assert [(i.path, i.code, i.value) for i in result.issues] == [(f"entities[{section['id']}].nominal_label", codes.INVALID_CHARACTER, None)]


def test_a_command_without_http_fails_at_the_candidates_stage_1(store):
    svc = service(store)
    pid = create(svc).project_id
    command = envelope(svc, pid, "AddSection", {"nominal_label": BAD_LABEL, "actual_width_m": 0.1, "actual_depth_m": 0.2})
    with pytest.raises(CommandRejected) as exc:
        svc.preview(pid, command, actor_id=ACTOR, now=T0)
    assert exc.value.result.code == "VALIDATION_FAILED"
    [issue] = exc.value.result.issues
    assert issue.code == codes.INVALID_CHARACTER and "args.nominal_label" in issue.related_paths
    before = (len(svc.list_revisions(pid)), len(svc.list_operations(pid)))
    # A commit sent past the routes would store the command in its audit row: both stores refuse it alike
    # with an unexpected error (§7), and nothing is written.
    with pytest.raises(Exception) as raised:
        svc.commit(pid, command, actor_id=ACTOR, now=T0)
    assert not isinstance(raised.value, ProjectError)
    assert (len(svc.list_revisions(pid)), len(svc.list_operations(pid))) == before


# --- 9. engine replies ---------------------------------------------------------------------------------------------


def raw(value) -> RawReply:
    return RawReply(json.dumps(value))  # json.dumps escapes U+0000 and lone surrogates, as an LLM's text would


def label_step(label: str) -> dict:
    return step("AddSection", nominal_label=label, actual_width_m=0.1, actual_depth_m=0.2)


GOOD = {"explanation": "e", "steps": [width(40 * FT)], "unsupported": None, "no_change_reason": None}
BAD_REPLIES = {
    "U+0000 in explanation": (raw(GOOD | {"explanation": f"e{NUL}"}), "explanation"),
    "U+0000 in a step argument": (raw(GOOD | {"steps": [width(40 * FT), label_step(BAD_LABEL)]}), "steps[1].args.nominal_label"),
    "U+0000 in a key inside steps": (raw(GOOD | {"steps": [{**width(40 * FT), "args": {**width(40 * FT)["args"], NUL: 1}}]}), "steps[0].args"),
    "lone surrogate in unsupported": (raw(GOOD | {"unsupported": "\ud800"}), "unsupported"),
    "U+0000 in a top-level key": (raw(GOOD | {NUL: 1}), ""),
    "typed reply, U+0000 in no_change_reason": (EngineReply(explanation="e", steps=[], unsupported=None, no_change_reason=NUL), "no_change_reason"),
}


@pytest.mark.parametrize("name", list(BAD_REPLIES))
def test_unstorable_reply_text_is_malformed_then_repaired(name):
    bad, path = BAD_REPLIES[name]
    fake = Fake(bad, reply([width(40 * FT)]))
    outcome = run(fake)
    assert outcome.attempts == ({"code": "VALIDATION_FAILED", "details": [{"path": path, "code": MALFORMED_REPLY}]},)
    assert outcome.outcome == "proposal" and len(fake.requests) == 2


def test_without_repair_the_outcome_is_invalid_and_the_bad_explanation_is_dropped():
    outcome = run(Fake(raw(GOOD | {"explanation": f"bad{NUL}"})))
    assert (outcome.outcome, outcome.explanation, len(outcome.attempts)) == ("invalid", "", 3)
    # A clean explanation beside a bad step is kept, as for any malformed reply.
    outcome = run(Fake(raw(GOOD | {"explanation": "kept", "steps": [label_step(BAD_LABEL)]})))
    assert (outcome.outcome, outcome.explanation) == ("invalid", "kept")


class BadReplies:
    """An engine whose every reply has U+0000 in its explanation."""

    identity = Fake().identity

    def __init__(self) -> None:
        self.calls = 0

    def propose(self, request, *, deadline):
        self.calls += 1
        return raw(GOOD | {"explanation": f"bad{NUL}", "steps": [label_step(f"x{NUL}")]})


def test_an_invalid_outcome_from_bad_replies_is_stored(store):
    engine = BadReplies()
    api = make(store, engine)
    pid = api.create()
    response = ask(api, pid, "Add a section")
    assert response.status_code == 201, response.json()
    body = response.json()
    assert (body["outcome"], body["explanation"], body["steps"], engine.calls) == ("invalid", "", [], 3)
    assert [a["details"][0]["path"] for a in body["attempts"]] == ["explanation"] * 3
    assert record(api, pid, body["proposal_id"]) == body


# --- 10. the memory store refuses what PostgreSQL cannot hold ---------------------------------------------------------


@pytest.mark.parametrize("bad", [NUL, "\ud800"], ids=["U+0000", "lone surrogate"])
@pytest.mark.parametrize("row", ["snapshot", "snapshot key", "operation", "price book", "proposal record"])
def test_stores_refuse_unstorable_text_alike(store, row, bad):
    svc = service(store)
    project = create(svc)
    pid, rev = project.project_id, project.revision_id
    with store.transaction() as tx:
        revision = tx.get_revision(pid, rev)
        operation = tx.list_operations(pid)[-1]
    with pytest.raises(Exception) as raised:
        with store.transaction() as tx:
            if row in ("snapshot", "snapshot key"):
                snapshot = json.loads(json.dumps(revision.snapshot))
                if row == "snapshot":
                    snapshot["building"]["name"] = bad
                else:
                    snapshot["building"][bad] = 1
                tx.insert_revision(replace(revision, revision_id=str(uuid.uuid4()), sequence=2, snapshot=snapshot))
            elif row == "operation":
                tx.insert_operation(replace(operation, operation_id=str(uuid.uuid4()), command_id=None, result="rejected",
                                            command={"args": {"nominal_label": bad}}, revision_id=None))
            elif row == "price book":
                tx.insert_price_book({"project_id": pid, "version": 1, "price_book_id": str(uuid.uuid4()),
                                      "book": book(**FULL_PRICES) | {"source": bad}, "set_by": ACTOR, "set_at": T0})
            else:
                insert_record(store, pid, rev, [], outcome="no_change", request_text=bad)
    assert not isinstance(raised.value, ProjectError)
    with store.transaction() as tx:
        assert [r.revision_id for r, _ in tx.list_revisions(pid)] == [rev]
        assert tx.list_operations(pid)[-1] == operation
        assert tx.get_price_book(pid) is None
        assert tx.list_proposals(pid, 10, None) == []


def test_memory_store_error_is_reported_as_internal():
    """A route that reaches the store with U+0000 returns 500 INTERNAL on the memory store too (§7)."""
    store = MemoryStore()
    api = make_api(store)
    pid = api.create()

    def unstorable(*args, **kwargs):
        with store.transaction() as tx:
            tx.insert_operation(OperationRow(str(uuid.uuid4()), pid, ACTOR, None, None, {"x": NUL}, None, None, "rejected", None, None, None, None, T0))

    api.service.set_price_book = unstorable  # a future path that skips the scan
    response = api.put(f"/api/v1/projects/{pid}/price-book", book(**FULL_PRICES))
    assert response.status_code == 500 and response.json()["error"]["code"] == "INTERNAL"


# --- 11. what stays allowed ------------------------------------------------------------------------------------------


ALLOWED = ["a\u0001b", "tab\there", "two\nlines", "\\u0000", "escaped \\\\u0000 too", "clef \U0001d11e", "é€"]


def test_allowed_strings_commit_and_read_back_unchanged(store):
    api = make_api(store)
    pid = api.create()
    for label in ALLOWED:
        assert text_problem(label) is None
        response = api.commit(pid, add_section(api, pid, label))
        assert response.status_code == 201, response.json()
    labels = {e["nominal_label"] for e in api.snapshot(pid)["entities"] if e["kind"] == "Section"}
    assert set(ALLOWED) <= labels
    sent = book(**FULL_PRICES) | {"source": ALLOWED[0] + ALLOWED[3], "geography": ALLOWED[5]}
    assert api.put(f"/api/v1/projects/{pid}/price-book", sent).status_code == 201
    stored = api.get(f"/api/v1/projects/{pid}/price-book").json()["price_book"]["book"]
    assert (stored["source"], stored["geography"]) == (sent["source"], sent["geography"])
    with store.transaction() as tx:
        rows = [o for o in tx.list_operations(pid) if o.command_type == "AddSection"]
    assert [o.command["args"]["nominal_label"] for o in rows] == ALLOWED


def test_text_problem():
    assert [text_problem(t) for t in ("", "plain", NUL, f"a{NUL}", "\ud800", f"{NUL}\udc00", f"\udbff{NUL}", "\U0001d11e")] == [
        None, None, codes.INVALID_CHARACTER, codes.INVALID_CHARACTER, codes.MALFORMED_JSON, codes.MALFORMED_JSON, codes.MALFORMED_JSON, None]
