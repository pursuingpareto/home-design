"""TEST-004 §7: random proposals of 1 to 20 steps through the API, against the whole-house invariants (vs-03.md §17).

Each example creates a project, draws a proposal from `test_sequences.draw_command` (targeted draws included), each
step drawn from the base view, and has a fake engine return it (`ScriptedEngine` with a per-example script; for a
drawn share of examples and the "repaired" shape, a first reply that fails, so repair runs). The record is checked against what `run_steps`
decides on the base. Then, for a `proposal`:

- AIP-4: the steps committed one at a time with MODEL-007 §5.3's step envelopes (the twin: the pure `propose` chain,
  the function every commit runs, from the same base, project, actor, and composite command ID) end in a snapshot
  equal to the candidate's, IDs included;
- AIP-5: the commit's revision and every diff ID equal the preview's, and impact is exact (`check_impact`, AC2-04);
- AIP-7: `check_revision`, and `check_transition` over the whole proposal (`steps=`, through the twin's revisions);
- AIP-6: in a quarter of the examples the proposal is rejected, or a routine edit makes it stale
  (`REVISION_CONFLICT`), and the head is unchanged.

For `invalid` and `no_change`, no step reaches the model: an `ApplyProposal` naming it is `PROPOSAL_NOT_OPEN`, and
the head is unchanged (AIP-6).

Under the `ci` profile (40 examples, derandomized) an outcome gate requires each outcome of TEST-004 §7.2 at least
once. A separate module from `test_sequences.py`, so that test's derandomized draw is not reshuffled (TEST-002 §17).
"""

from __future__ import annotations

import copy
import hashlib
import json
import uuid
from datetime import timedelta
from typing import Any

import pytest
from hypothesis import HealthCheck, event, given, settings
from hypothesis import strategies as st

from api_support import NeverLimits, make_api
from homedesign.ai.engine import EngineReply
from homedesign.ai.scripted import ScriptedEngine
from homedesign.model.canonical import canonical_json
from homedesign.model.commands import mint, propose
from homedesign.model.commands.proposal import step_command_id
from homedesign.model.schema import Snapshot
from homedesign.project import MemoryStore
from homedesign.project.timefmt import format_timestamp
from integration.invariants import RevisionView, assert_unchanged, check_impact, check_revision, check_transition, project_state
from integration.test_sequences import _is_ci_profile, _rounded, draw_command, draw_targeted, no_local_constants
from test_project import ACTOR

PROJECT_ID = "6b2f4e1a-8c3d-4a5b-9e7f-1d2c3b4a5f60"
_NS = uuid.UUID("2c9e7a41-5d3b-4f6a-8b1e-7a6c5d4e3f20")
REQUEST = "the drawn proposal"
CREATING = {"AddSection": "section", "AddOpening": "opening"}
# Targeted edits that are usually accepted on the created house, also when drawn from the base view and chained.
VALID_TARGETS = [
    "roof pitch only", "roof overhang only", "joist spacing keeping the count", "section with existing dimensions", "connection type allowed",
    "opening offset only", "opening sill only", "opening height only", "opening narrowed", "stories accepted", "footprint accepted",
]
# Steps that are always rejected on the created house (D032, D034, MODEL-005 §5): the bad step of a failing first reply.
FAILING_TARGETS = ["footprint rejected", "stories rejected", "roof rejected", "frame rejected", "section rejected"]
SHAPES = ["random", "valid", "cancelling", "reference", "late invalid", "repaired"]


# --- drawing a proposal -------------------------------------------------------------------------


def draw_plan(data: st.DataObject) -> tuple[str, int, bool]:
    """The example's shape, length, and whether its first reply fails. Hypothesis builds examples by mutating earlier
    ones, so their first choices repeat: drawn with `sampled_from`, 40 examples missed whole shapes. As TEST-003 §7.2 did,
    the choices come from a hash of one drawn integer instead, which is deterministic and replays exactly. The length is
    skewed short (§7.1): half 1–3 steps, a quarter 4–10, a quarter 11–20."""
    plan = hashlib.sha256(str(data.draw(st.integers(0, 2**31 - 1), label="plan")).encode()).digest()
    shape = SHAPES[plan[0] % len(SHAPES)]
    low, high = ((1, 3), (1, 3), (4, 10), (11, 20))[plan[1] % 4]
    repair = shape == "repaired" or plan[2] % 4 == 0  # a first reply that fails: the "repaired" shape, and a quarter of the others
    return shape, data.draw(st.integers(low, high), label="length"), repair


def as_step(drawn: tuple[str, dict[str, Any]]) -> dict[str, Any]:
    return {"type": drawn[0], "args": drawn[1]}


def restore(base: RevisionView, step: dict[str, Any]) -> dict[str, Any] | None:
    """The step that sets back what `step` changed, from the base view, or None when it has no inverse here."""
    type_, args = step["type"], step["args"]
    if type_ == "SetGableRoofParameters":
        roof = base.one("GableRoof")
        return {"type": type_, "args": {"pitch_rad": roof["pitch_rad"], "eave_overhang_m": roof["eave_overhang_m"]}}
    if type_ == "SetFrameParameters":
        return {"type": type_, "args": dict(base.one("FrameSystem")["parameters"])}
    if type_ == "SetConnectionType":
        current = base.one("FrameSystem")["connection_defaults"][args["junction_class"]]
        return {"type": type_, "args": {"junction_class": args["junction_class"], "connection_type": current}}
    if type_ == "SetOpening":
        opening = next(o for o in base.entities("Opening") if o["id"] == args["opening_id"])
        return {"type": type_, "args": {"opening_id": opening["id"], **{f: opening[f] for f in ("width_m", "height_m", "sill_height_m", "offset_m")}}}
    if type_ == "SetStoryHeights":
        levels = sorted(base.entities("Level"), key=lambda level: level["index"])[:2]
        return {"type": type_, "args": {"story_heights_m": [level["story_height_m"] for level in levels]}}
    if type_ == "SetFootprintDimensions":
        footprint = base.one("Footprint")
        return {"type": type_, "args": {"width_m": footprint["width_m"], "depth_m": footprint["depth_m"]}}
    return None


def draw_proposal(data: st.DataObject, base: RevisionView, shape: str, n: int) -> list[dict[str, Any]]:
    """`n` steps (at most 20) of the given shape, each drawn from the base view."""
    history = [base.revision_id]
    valid = lambda: as_step(draw_targeted(data, base, history, target=data.draw(st.sampled_from(VALID_TARGETS), label="valid target")))  # noqa: E731
    if shape == "random":
        return [as_step(draw_command(data, base, history)) for _ in range(n)]
    if shape in ("valid", "repaired"):  # "repaired": the first reply fails (draw_plan), so repair runs on valid steps
        return [valid() for _ in range(n)]
    if shape == "cancelling":  # each change, then its inverse: the combined change is a no-op (D045)
        changes = [step for step in (valid() for _ in range(max(1, n // 2))) if restore(base, step) is not None] or [as_step(draw_targeted(data, base, history, target="roof pitch only"))]
        return changes + [restore(base, step) for step in reversed(changes)]  # type: ignore[misc]
    if shape == "reference":  # D101: a new section, used by a later step through its step reference
        width = data.draw(st.floats(0.1, 0.3), label="section width")
        role = data.draw(st.sampled_from(["POST", "BEAM", "PURLIN", "KNEE_BRACE"]), label="role")
        steps = [{"type": "AddSection", "args": {"nominal_label": "drawn", "actual_width_m": width, "actual_depth_m": width + 0.05}},
                 {"type": "SetMemberSection", "args": {"role": role, "section_id": {"created_by_step": 0}}}]
        return steps + [valid() for _ in range(max(0, n - 2))]
    # "late invalid": valid steps, then one that is always rejected, at a step other than the first.
    steps = [valid() for _ in range(max(1, n - 1))]
    return steps + [as_step(draw_targeted(data, base, history, target=data.draw(st.sampled_from(FAILING_TARGETS), label="failing target")))]


def engine_for(replies: list[list[dict[str, Any]]]) -> ScriptedEngine:
    """The fake engine: the scripted engine with a script of this example's replies, one per attempt (the last repeats)."""
    reply = lambda steps: lambda ctx: EngineReply(explanation="The drawn steps.", steps=copy.deepcopy(steps), unsupported=None, no_change_reason=None)  # noqa: E731
    return ScriptedEngine({REQUEST: tuple(reply(steps) for steps in replies)})


# --- the twin (AIP-4) ----------------------------------------------------------------------------


def one_at_a_time(base: Snapshot, steps: list[dict[str, Any]], apply_command_id: str, at: str) -> list[Snapshot]:
    """MODEL-007 §5.3 by hand: each step sent alone with its minted envelope on the previous step's revision, step
    references resolved to the IDs their steps minted. Returns the revision after each step."""
    ids = [step_command_id(base.project_id, ACTOR, apply_command_id, k) for k in range(len(steps))]
    revisions, current = [], base
    for k, raw in enumerate(steps):
        args = copy.deepcopy(raw["args"])
        for name, value in args.items():
            if isinstance(value, dict) and "created_by_step" in value:
                j = value["created_by_step"]
                args[name] = mint("entity", base.project_id, ACTOR, ids[j], CREATING[steps[j]["type"]])
        envelope = {"command_id": ids[k], "project_id": base.project_id, "base_revision_id": current.revision_id, "type": raw["type"], "args": args}
        result = propose(current, envelope, actor_id=ACTOR, at=at)
        assert result.accepted, (k, raw, result.rejection.to_dict())
        current = result.change.candidate
        revisions.append(current)
    return revisions


def content(snapshot: dict[str, Any]) -> bytes:
    """The model without its revision metadata: building and entities, IDs included."""
    return canonical_json({"building": snapshot["building"], "entities": sorted(snapshot["entities"], key=lambda e: e["id"])})


def entity_view(snapshot: Snapshot) -> RevisionView:
    return RevisionView(snapshot.revision_id, snapshot.model_dump(mode="json"), b"", {})


# --- the expected record --------------------------------------------------------------------------


def expected_record(base: Snapshot, replies: list[list[dict[str, Any]]], at: str) -> tuple[str, list[dict[str, Any]], list[str]]:
    """What `decide` must store, from `run_steps` on the base alone: (outcome, failed attempts' codes and first paths)."""
    from homedesign.ai.decide import error_envelope
    from homedesign.model.commands.proposal import run_steps

    runs = [run_steps(base, steps, apply_command_id=str(uuid.uuid5(_NS, "check")), actor_id=ACTOR, at=at) for steps in replies]
    failures = []
    for attempt in range(3):  # one try and two repairs (D097); the last reply repeats
        k = min(attempt, len(replies) - 1)
        if runs[k].accepted:
            unchanged = content(runs[k].candidate.model_dump(mode="json")) == content(base.model_dump(mode="json"))
            return ("no_change" if unchanged else "proposal"), failures, replies[k]
        failures.append(error_envelope(runs[k].rejection)["code"])
    return "invalid", failures, []


def failing_step(attempt: dict[str, Any]) -> int:
    """The step an attempt's errors name (MODEL-007 §5.4: every detail is under `steps[k]` or relates to it)."""
    for detail in attempt["details"]:
        for path in (detail["path"], *detail.get("related_paths", [])):
            if path.startswith("steps["):
                return int(path[len("steps[") : path.index("]")])
    raise AssertionError(attempt)


# --- the outcome gate (TEST-004 §7.2) --------------------------------------------------------------

OUTCOMES: set[str] = set()
REQUIRED = {
    "accepted: 1 step", "accepted: 2-10 steps", "accepted: 11-20 steps", "accepted: a step reference", "invalid after 3 attempts",
    "proposal after a repair", "no_change from cancelling steps", "rejected at a step other than the first", "stale apply", "rejected",
}


def outcome(name: str) -> None:
    event(name)
    OUTCOMES.add(name)


def missing_outcomes(outcomes: set[str]) -> list[str]:
    return sorted(REQUIRED - outcomes)


@pytest.fixture(scope="module")
def proposal_gate(request):
    """Under the derandomized `ci` profile, the 40 examples must reach every outcome above (TEST-004 §7.2)."""
    OUTCOMES.clear()
    failed_before = request.session.testsfailed
    with no_local_constants():
        yield
    if not _is_ci_profile() or request.session.testsfailed > failed_before:
        return
    missing = missing_outcomes(OUTCOMES)
    assert not missing, f"the `ci` proposal sequences no longer reach: {missing}; review the draw (TEST-004 §7.2)"


def test_proposal_gate_names_every_missing_outcome():
    assert missing_outcomes(set(REQUIRED)) == []
    assert missing_outcomes(REQUIRED - {"stale apply", "accepted: 11-20 steps"}) == ["accepted: 11-20 steps", "stale apply"]


def test_check_transition_over_steps_allows_only_what_the_steps_do():
    """TEST-004 §7.3: across a proposal, an opening changes only under a SetOpening on it, disappears only under a
    RemoveOpening on it (or with its wall), and only AddOpening steps add openings; a key retired and made again
    between steps may get a new ID."""
    from conftest import FIXTURE

    before = RevisionView("r", copy.deepcopy(FIXTURE), b"", {})
    first, second = sorted(before.entities("Opening"), key=lambda o: o["id"])[:2]

    def after(change) -> RevisionView:
        doc = copy.deepcopy(FIXTURE)
        change(doc)
        return RevisionView("s", doc, b"", {})

    def opening_of(doc, opening):
        return next(e for e in doc["entities"] if e["id"] == opening["id"])

    step = lambda type_, **args: {"type": type_, "args": args}  # noqa: E731
    roof = step("SetGableRoofParameters", pitch_rad=0.5, eave_overhang_m=0.6)
    moved = after(lambda d: opening_of(d, second).update(offset_m=second["offset_m"] + 0.01))
    with pytest.raises(AssertionError, match="changed silently"):
        check_transition(before, moved, steps=[roof, step("SetOpening", opening_id=first["id"])])
    check_transition(before, moved, steps=[roof, step("SetOpening", opening_id=second["id"])])
    gone = after(lambda d: d["entities"].remove(opening_of(d, first)))
    with pytest.raises(AssertionError, match="disappeared"):
        check_transition(before, gone, steps=[roof])
    check_transition(before, gone, steps=[roof, step("RemoveOpening", opening_id=first["id"])])
    extra = after(lambda d: d["entities"].extend({**opening_of(d, first), "id": f"00000000-0000-4000-8000-0000000000a{k}"} for k in (1, 2)))
    with pytest.raises(AssertionError, match="added openings"):
        check_transition(before, extra, steps=[step("AddOpening"), roof])
    check_transition(before, extra, steps=[step("AddOpening"), step("AddOpening")])
    reminted = after(lambda d: next(e for e in d["entities"] if e["kind"] == "Wall").update(id="00000000-0000-4000-8000-0000000000bb"))
    with pytest.raises(AssertionError, match="Wall IDs changed"):
        check_transition(before, reminted, steps=[roof])
    key = next(e for e in before.entities("Wall"))["generation_key"]
    retired = after(lambda d: d["entities"].remove(next(e for e in d["entities"] if e.get("generation_key") == key)))
    check_transition(before, reminted, steps=[roof], through=[retired])  # retired by one step, made again by a later one
    with pytest.raises(AssertionError, match="not both"):
        check_transition(before, before, command=roof, steps=[roof])


# --- the property ------------------------------------------------------------------------------------


@settings(suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large], deadline=None)
@given(data=st.data())
def test_random_proposals_keep_every_invariant(proposal_gate, data):
    shape, n, repair = draw_plan(data)
    # The engine needs the base to draw from, and the app needs the engine: the script is filled in once the project exists.
    script: dict[str, tuple[Any, ...]] = {}
    api = make_api(MemoryStore(), project_id_factory=lambda: PROJECT_ID, ai_engine=ScriptedEngine(script), ai_limiter=NeverLimits())
    created = api.post("/api/v1/projects", {"command_id": str(uuid.uuid5(_NS, "create")), "type": "CreateReferenceProject", "args": {}})
    pid = created.json()["project_id"]
    base = check_revision(api, pid, api.head(pid))
    base_snapshot = api.service.get_revision(pid, base.revision_id)

    steps = draw_proposal(data, base, shape, n)[:20]
    replies = [steps]
    if repair:
        bad = as_step(draw_targeted(data, base, [base.revision_id], target=data.draw(st.sampled_from(FAILING_TARGETS), label="repaired step")))
        position = data.draw(st.integers(0, min(len(steps), 19)), label="bad position")
        replies = [(steps[:position] + [bad] + steps[position:])[:20], steps]
    script.update(engine_for(replies).script)
    # What follows the create (TEST-004 §7.1: a quarter rejected or made stale) comes from a hash of the drawn steps,
    # which differ between examples even when the plan's integer repeats.
    digest = hashlib.sha256(json.dumps(_rounded(steps), sort_keys=True).encode()).digest()
    after_create = ("apply", "apply", "apply", "reject", "stale")[digest[0] % 5]
    event(f"shape: {shape}; {len(steps)} steps; repair: {repair}")

    # Create: the record is what run_steps decides on the base, and nothing changes (AC3-01.2).
    api.clock.now += timedelta(minutes=1)
    at = format_timestamp(api.clock.now)  # as the service stamps the steps' revisions
    before = project_state(api, pid)
    response = api.post(f"/api/v1/projects/{pid}/proposals", {"request_key": str(uuid.uuid5(_NS, "request")), "request_text": REQUEST})
    assert response.status_code == 201, response.text
    record = response.json()
    assert_unchanged(before, project_state(api, pid))
    expected, failure_codes, accepted_steps = expected_record(base_snapshot, replies, at)
    assert (record["outcome"], [a["code"] for a in record["attempts"]]) == (expected, failure_codes), (record["outcome"], record["attempts"], steps)
    if record["attempts"] and any(failing_step(a) > 0 for a in record["attempts"]):
        outcome("rejected at a step other than the first")

    apply = {"command_id": str(uuid.uuid5(_NS, "apply")), "project_id": pid, "base_revision_id": base.revision_id, "type": "ApplyProposal",
             "args": {"proposal_id": record["proposal_id"]}}
    if record["outcome"] != "proposal":
        assert record["steps"] == [] and record["status"] is None
        if record["outcome"] == "invalid":
            assert len(record["attempts"]) == 3
            outcome("invalid after 3 attempts")
        elif shape == "cancelling":
            assert record["no_change_reason"], record
            outcome("no_change from cancelling steps")
        # No step reaches the model: ApplyProposal names no open proposal (AIP-6).
        for response in (api.preview(pid, apply), api.commit(pid, apply)):
            assert (response.status_code, response.json()["error"]["details"][0]["code"]) == (422, "PROPOSAL_NOT_OPEN"), response.text
        assert_unchanged(before, project_state(api, pid))
        return

    assert record["steps"] == accepted_steps == steps and record["status"] == "open", record
    if record["attempts"]:
        outcome("proposal after a repair")

    # Preview: always consequential, listing the steps as stored (AC3-03.1, AC3-04.1).
    preview = api.preview(pid, apply)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["confirmation_required"] and [(s["type"], s["args"]) for s in body["steps"]] == [(s["type"], s["args"]) for s in steps]

    if after_create != "apply":
        api.clock.now += timedelta(minutes=1)
        if after_create == "reject":
            rejected = api.post(f"/api/v1/projects/{pid}/proposals/{record['proposal_id']}/reject", {})
            assert (rejected.status_code, rejected.json()["status"]) == (200, "rejected"), rejected.text
            outcome("rejected")
            refused = api.commit(pid, apply, body["preview_token"])
            assert (refused.status_code, refused.json()["error"]["details"][0]["code"]) == (422, "PROPOSAL_NOT_OPEN"), refused.text
            assert_unchanged(before, project_state(api, pid))
            return
        # A routine edit moves the head: the proposal is stale, and applying it changes nothing (AC3-03.3).
        edit = {"command_id": str(uuid.uuid5(_NS, "edit")), "project_id": pid, "base_revision_id": base.revision_id, "type": "AddSection",
                "args": {"nominal_label": "edit", "actual_width_m": 0.1, "actual_depth_m": 0.2}}
        assert api.commit(pid, edit).status_code == 201
        moved = project_state(api, pid)
        on_head = {**apply, "command_id": str(uuid.uuid5(_NS, "apply-on-head")), "base_revision_id": moved.head}
        for stale in (api.preview(pid, on_head), api.commit(pid, on_head), api.commit(pid, apply, body["preview_token"])):
            assert (stale.status_code, stale.json()["error"]["code"]) == (409, "REVISION_CONFLICT"), stale.text
        assert api.get(f"/api/v1/projects/{pid}/proposals/{record['proposal_id']}").json()["status"] == "superseded"
        outcome("stale apply")
        assert_unchanged(moved, project_state(api, pid))
        return

    # Commit with the token (AIP-5): the revision and every diff ID are the preview's, and impact is exact. The
    # committed revision is the previewed candidate, and the twin ends where it does, IDs included (AIP-4).
    commit = api.commit(pid, apply, body["preview_token"])
    assert commit.status_code == 201, commit.text
    assert commit.json()["revision_id"] == body["revision_id"]
    after = check_revision(api, pid, body["revision_id"])
    twin = one_at_a_time(base_snapshot, steps, apply["command_id"], at)
    assert content(after.snapshot) == content(twin[-1].model_dump(mode="json"))
    for kind, key in (("TimberMember", "members"), ("Connection", "connections"), ("Wall", "walls"), ("WallFramingPiece", "wall_framing")):
        old, new = ({e["id"]: e for e in view.entities(kind)} for view in (base, after))
        diff = body[key]  # added and removed name {id, generation_key}; updated names IDs
        keyed = lambda records: sorted((e["id"], e["generation_key"]) for e in records)  # noqa: E731
        assert keyed(diff["added"]) == keyed(new[i] for i in new.keys() - old.keys()), kind
        assert keyed(diff["removed"]) == keyed(old[i] for i in old.keys() - new.keys()), kind
        assert sorted(diff["updated"]) == sorted(i for i in old.keys() & new.keys() if old[i] != new[i]), kind
    check_impact(base, after, body["impacted_artifacts"])
    check_transition(base, after, steps=steps, through=[entity_view(s) for s in twin[:-1]])  # AIP-7
    record = api.get(f"/api/v1/projects/{pid}/proposals/{record['proposal_id']}").json()
    assert (record["status"], record["revision_id"]) == ("applied", after.revision_id)
    outcome("accepted: 1 step" if len(steps) == 1 else "accepted: 2-10 steps" if len(steps) <= 10 else "accepted: 11-20 steps")
    if any(isinstance(v, dict) and "created_by_step" in v for s in steps for v in s["args"].values()):
        outcome("accepted: a step reference")
