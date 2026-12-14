"""ALT-001 §11, §16 items 1 and 14: the routes, owner-only (D050), every body and response validated against the committed
OpenAPI document by ``Api``. The services' behavior is tested in test_alternatives.py."""

from __future__ import annotations

import json

import pytest

from api_support import complete_book, make_api
from homedesign.analysis.settings import AnalysisSettings
from homedesign.dependencies import default_registry
from homedesign.estimating.settings import EstimatingSettings
from homedesign.project import MemoryStore
from test_project import cid
from test_site import standin_lookup


@pytest.fixture
def api():
    registry = default_registry(analysis=AnalysisSettings("test"), estimating=EstimatingSettings("test"))
    return make_api(MemoryStore(), registry, site_lookup=standin_lookup())


def base(pid: str) -> str:
    return f"/api/v1/projects/{pid}"


def test_the_routes_end_to_end(api):
    pid = api.create()
    assert api.put(base(pid) + "/price-book", complete_book()).status_code == 201
    offers = api.get(base(pid) + "/alternatives/ready-made").json()["offers"]
    assert [o["kind"] for o in offers] == ["other_wall_assembly", "engineered_connections"]
    created = api.post(base(pid) + "/alternatives", {"request_key": cid(), "label": "All engineered connections",
                                                     "origin": {"kind": "ready_made", "ready_made": "engineered_connections"}})
    assert created.status_code == 201
    aid = created.json()["alternative_id"]
    user = api.post(base(pid) + "/alternatives", {"request_key": cid(), "label": "Mine", "origin": {"kind": "user"}}).json()["alternative_id"]
    step = {"type": "SetConnectionType", "args": {"junction_class": "brace", "connection_type": "STEEL_KNIFE_PLATE"}}
    preview = api.post(base(pid) + f"/alternatives/{user}/steps/preview", {"version": 1, "step": step})
    assert preview.status_code == 200 and preview.json()["classification"] == "consequential" and "preview_token" not in preview.json()
    key = cid()
    appended = api.post(base(pid) + f"/alternatives/{user}/steps", {"request_key": key, "version": 1, "step": step})
    assert appended.status_code == 201 and appended.json()["version"] == 2
    assert api.post(base(pid) + f"/alternatives/{user}/steps", {"request_key": key, "version": 1, "step": step}).status_code == 200
    stale = api.post(base(pid) + f"/alternatives/{user}/steps", {"request_key": cid(), "version": 1, "step": step})
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "ALTERNATIVE_VERSION_CONFLICT"
    noop = api.post(base(pid) + f"/alternatives/{user}/steps", {"request_key": cid(), "version": 2, "step": step})
    assert noop.status_code == 422 and noop.json()["error"]["details"][0]["code"] == "ALTERNATIVE_STEP_NOOP"
    removed = api.post(base(pid) + f"/alternatives/{user}/steps/remove-last", {"request_key": cid(), "version": 2})
    assert removed.status_code == 201 and removed.json()["steps"] == []
    listed = api.get(base(pid) + "/alternatives").json()
    assert [a["alternative_id"] for a in listed["alternatives"]] == [user, aid] and listed["next_before"] is None
    assert api.get(base(pid) + f"/alternatives/{user}?version=2").json()["steps"] == [step]
    assert api.get(base(pid) + f"/alternatives/{aid}/views").json()["plan2d"]["head"] is False
    snapshot = api.get(base(pid) + f"/alternatives/{aid}/snapshot")
    assert snapshot.status_code == 200 and json.loads(snapshot.content)["project_id"] == pid
    detail = api.get(base(pid) + f"/alternatives/{aid}/artifacts/embodied_carbon").json()
    assert detail["status"] == "CURRENT" and detail["head"] is False and detail["payload"]["totals"] == {"low_kg": 10540, "high_kg": 20366}
    assert api.put(base(pid) + "/targets", {"format": 1, "carbon_kg": 10_400}).status_code == 201
    assert api.get(base(pid) + "/targets").json()["targets"]["version"] == 1
    comparison = api.get(base(pid) + "/comparison").json()
    assert [c["source"]["kind"] for c in comparison["columns"]] == ["current", "alternative", "alternative"]
    assert comparison["columns"][1]["targets"]["carbon"]["text"] == "Over target"
    assert api.get(base(pid) + f"/comparison?alternatives={aid}").json()["lowest_carbon"] == {"result": "lowest", "column": 0, "over_capacity": True}
    readiness = api.get(base(pid) + "/data-readiness").json()
    assert readiness["site"]["set"] is False and readiness["items"][0]["source"] == "checks"
    # choose through the commit routes
    command = api.command(pid, "ApplyAlternative", {"alternative_id": aid, "version": 1})
    committed = api.preview_commit(pid, command)
    assert committed.status_code == 201
    revisions = api.get(base(pid) + "/revisions").json()["revisions"]
    assert revisions[-1]["alternative_id"] == aid and revisions[-1]["command_type"] == "ApplyAlternative"
    assert api.get(base(pid) + f"/alternatives/{aid}").json()["status"] == "chosen"
    assert api.get(base(pid) + f"/alternatives/{user}").json()["status"] == "out_of_date"
    recreated = api.post(base(pid) + f"/alternatives/{user}/recreate", {"request_key": cid()})
    assert recreated.status_code == 201 and recreated.json()["origin"]["kind"] == "recreated"
    discarded = api.post(base(pid) + f"/alternatives/{user}/discard", {})
    assert discarded.status_code == 200 and discarded.json()["status"] == "discarded"
    chosen = api.post(base(pid) + f"/alternatives/{aid}/discard", {})
    assert chosen.status_code == 422 and chosen.json()["error"]["details"][0]["code"] == "ALTERNATIVE_NOT_OPEN"
    assert api.get(base(pid) + f"/data-readiness?revision_id={revisions[0]['revision_id']}").json()["revision_id"] == revisions[0]["revision_id"]


def test_owner_only(api):
    pid = api.create()
    aid = api.post(base(pid) + "/alternatives", {"request_key": cid(), "label": "Mine", "origin": {"kind": "user"}}).json()["alternative_id"]
    for method, path, body in (
        ("GET", "/alternatives", None), ("GET", "/alternatives/ready-made", None), ("GET", f"/alternatives/{aid}", None),
        ("POST", "/alternatives", {"request_key": cid(), "label": "x", "origin": {"kind": "user"}}),
        ("POST", f"/alternatives/{aid}/steps/preview", {"version": 1, "step": {"type": "AddSection", "args": {}}}),
        ("POST", f"/alternatives/{aid}/discard", {}), ("POST", f"/alternatives/{aid}/recreate", {"request_key": cid()}),
        ("GET", f"/alternatives/{aid}/views", None), ("GET", f"/alternatives/{aid}/snapshot", None),
        ("GET", f"/alternatives/{aid}/artifacts/plan2d", None), ("GET", "/comparison", None), ("GET", "/targets", None),
        ("PUT", "/targets", {"format": 1}), ("GET", "/data-readiness", None),
    ):
        response = api.call(method, base(pid) + path, token="tok-b", json_body=body)
        assert response.status_code == 404, (method, path)
    other = api.create(token="tok-b")
    assert api.get(base(other) + f"/alternatives/{aid}", token="tok-b").status_code == 404  # another project's alternative


def test_refusals_and_codes(api):
    pid = api.create()
    for _ in range(3):
        api.post(base(pid) + "/alternatives", {"request_key": cid(), "label": "x", "origin": {"kind": "user"}})
    limit = api.post(base(pid) + "/alternatives", {"request_key": cid(), "label": "x", "origin": {"kind": "user"}}).json()["error"]
    assert (limit["code"], limit["details"]) == ("VALIDATION_FAILED", [{"path": "", "code": "ALTERNATIVE_LIMIT", "value": 3}])
    not_offered = api.post(base(pid) + "/alternatives", {"request_key": cid(), "label": "x",
                                                         "origin": {"kind": "ready_made", "ready_made": "traditional_connections"}}).json()["error"]
    assert not_offered["details"][0]["code"] in ("ALTERNATIVE_LIMIT", "READY_MADE_NOT_OFFERED")
    assert api.get(base(pid) + "/alternatives/" + cid()).status_code == 404
    assert api.get(base(pid) + "/comparison?alternatives=nope").status_code == 422
    targets = api.put(base(pid) + "/targets", {"format": 1, "budget": {"currency": "EUR", "amount_minor": 5}}).json()["error"]
    assert (targets["code"], targets["details"][0]["code"]) == ("UNSUPPORTED_CONFIGURATION", "UNSUPPORTED_VALUE")
    assert api.get(base(pid) + "/targets").json() == {"targets": None}
