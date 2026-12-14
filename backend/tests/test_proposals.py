"""MODEL-007 §11: `ApplyProposal`, a stored proposal's steps applied as one command (D092, D099–D101).

The pure tests run `propose` on Reference House 001 v3 with a `ProposalInput`; the service tests use a
`MemoryProposalSource` against the in-memory and PostgreSQL stores.
"""

from __future__ import annotations

import copy
import json
import uuid
from typing import Any

import jsonschema
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from api_support import conforms, make_api
from proposal_support import StoreSource
from homedesign.model import codes, validate_value
from homedesign.model.canonical import snapshot_fingerprint
from homedesign.model.commands import (
    CLASSIFICATION,
    CLASSIFICATION_VERSION,
    PROPOSAL_STEP_TYPES,
    ProposalInput,
    mint,
    propose,
    run_steps,
    step_command_id,
)
from homedesign.model.jcs import canonical_json
from homedesign.model.limits import PROPOSAL_MAX_STEPS
from homedesign.model.schema_export import COMMANDS_SCHEMA_PATH
from homedesign.project import (
    CommandRejected,
    MemoryProposalSource,
    MemoryStore,
    PreviewExpired,
    PreviewInvalid,
    PreviewRequired,
    ProjectService,
    RevisionConflict,
)
from test_commands import ACTOR, ACTOR_B, AT, BASE, P, P2, create as create_pure
from test_project import KEY, T0, at, create, head

VF, UC = "VALIDATION_FAILED", "UNSUPPORTED_CONFIGURATION"
FT = 0.3048
IN = FT / 12
APPLY = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
PROP = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
AI_WARNING = "AI_GENERATED_UNVERIFIED"


# --- helpers ----------------------------------------------------------------------------------------


def of_kind(snapshot, kind):
    return [e for e in snapshot.entities if e.kind == kind]


def content(snapshot) -> bytes:
    value = snapshot.model_dump(mode="json")
    return canonical_json({"building": value["building"], "entities": sorted(value["entities"], key=lambda e: e["id"])})


def apply_cmd(base=BASE, proposal_id=PROP, command_id=APPLY, **overrides) -> dict[str, Any]:
    return {
        "command_id": command_id,
        "project_id": base.project_id,
        "base_revision_id": base.revision_id,
        "type": "ApplyProposal",
        "args": {"proposal_id": proposal_id},
    } | overrides


def proposal(steps, base=BASE, *, is_open=True, proposal_id=PROP, project_id=None) -> ProposalInput:
    return ProposalInput(proposal_id, project_id or base.project_id, base.revision_id, is_open, steps)


def apply(steps, base=BASE, actor=ACTOR, **kw):
    return propose(base, apply_cmd(base), actor_id=actor, at=AT, proposal=proposal(steps, base, **kw))


def accepted(steps, base=BASE):
    result = apply(steps, base)
    assert result.accepted, result.rejection.to_dict()
    return result.change


def rejected(steps, base=BASE, **kw):
    result = apply(steps, base, **kw)
    assert not result.accepted
    return result.rejection


def issues(rejection):
    return [(i.code, i.path, set(i.related_paths)) for i in rejection.issues]


def step(type_, **args):
    return {"type": type_, "args": args}


def sequential(steps, base=BASE, apply_command_id=APPLY, actor=ACTOR):
    """MODEL-007 §5.3 by hand: each step sent alone with its minted envelope, references resolved here."""
    ids = [step_command_id(base.project_id, actor, apply_command_id, k) for k in range(len(steps))]
    keys = {"AddSection": "section", "AddOpening": "opening"}
    candidate, results = base, []
    for k, s in enumerate(steps):
        args = copy.deepcopy(s["args"])
        for name, value in args.items():
            if isinstance(value, dict) and "created_by_step" in value:
                j = value["created_by_step"]
                args[name] = mint("entity", base.project_id, actor, ids[j], keys[steps[j]["type"]])
        envelope = {"command_id": ids[k], "project_id": base.project_id, "base_revision_id": candidate.revision_id, "type": s["type"], "args": args}
        result = propose(candidate, envelope, actor_id=actor, at=AT)
        results.append(result)
        if not result.accepted:
            return candidate, results
        candidate = result.change.candidate
    return candidate, results


SECTIONS = {s.nominal_label: s for s in of_kind(BASE, "Section")}
STUD = next(d for d in of_kind(BASE, "AssemblyDefinition") if d.label == "stud-infill")
FRAME = of_kind(BASE, "FrameSystem")[0]
GRID = of_kind(BASE, "TimberGrid")[0]
FOOTPRINT = of_kind(BASE, "Footprint")[0]
OPENINGS = sorted(of_kind(BASE, "Opening"), key=lambda o: o.id)
WALLS = {w.generation_key: w for w in of_kind(BASE, "Wall")}
L1_WALL = "wall/axis-y/x3/y1-y2/level-1"
WINDOW = next(o for o in OPENINGS if o.wall_id == WALLS[L1_WALL].id)


def lines(axis, grid=GRID):
    return [{"id": line.id, "fraction": line.fraction} for line in getattr(grid, axis)]


def set_opening(o, **change):
    return step("SetOpening", opening_id=o.id, **({k: getattr(o, k) for k in ("width_m", "height_m", "sill_height_m", "offset_m")} | change))


def add_section(label="10x10", size=0.2413):
    return step("AddSection", nominal_label=label, actual_width_m=size, actual_depth_m=size)


def width(w):
    return step("SetFootprintDimensions", width_m=w, depth_m=FOOTPRINT.depth_m)


def add_window(wall_key=L1_WALL, offset=9 * FT):
    return step("AddOpening", wall_id=WALLS[wall_key].id, opening_kind="WINDOW", width_m=1 * FT, height_m=1 * FT, sill_height_m=6 * FT, offset_m=offset)


# --- 1. parsing (AC3-02) -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "args, code, path",
    [
        ({}, "MISSING_FIELD", "args.proposal_id"),
        ({"proposal_id": "B" * 8}, "INVALID_UUID", "args.proposal_id"),
        ({"proposal_id": 7}, "WRONG_TYPE", "args.proposal_id"),
        ({"proposal_id": PROP, "steps": []}, "UNKNOWN_FIELD", "args.steps"),
    ],
)
def test_parsing(args, code, path):
    result = propose(BASE, apply_cmd(args=args), actor_id=ACTOR, at=AT, proposal=proposal([width(12.192)]))
    assert result.rejection.code == VF and issues(result.rejection) == [(code, path, set())]


def test_command_schema_has_apply_proposal():
    validator = jsonschema.Draft202012Validator(json.loads(COMMANDS_SCHEMA_PATH.read_text(encoding="utf-8")))
    validator.validate(apply_cmd())
    assert not validator.is_valid(apply_cmd(args={"proposal_id": PROP, "x": 1}))
    assert not validator.is_valid(apply_cmd(args={}))


# --- 2. chained equals sequential --------------------------------------------------------------------

STEP_SETS = {
    "section, posts, width": [add_section(), step("SetMemberSection", role="POST", section_id={"created_by_step": 0}), width(40 * FT)],
    "stories, roof, frame, connection": [
        step("SetStoryHeights", story_heights_m=[3.048, 2.7432]),
        step("SetGableRoofParameters", pitch_rad=0.5, eave_overhang_m=0.6096),
        step("SetFrameParameters", **(FRAME.parameters.model_dump() | {"joist_spacing_m": 0.4064})),
        step("SetConnectionType", junction_class="post-beam", connection_type="STEEL_KNIFE_PLATE"),
    ],
    "assembly, openings, grid": [
        step("SetWallAssembly", assembly_definition_id=STUD.id),
        add_window(),
        set_opening(WINDOW, width_m=WINDOW.width_m - 6 * IN),
        step("SetOpening", opening_id={"created_by_step": 1}, width_m=1 * FT, height_m=1 * FT, sill_height_m=6 * FT, offset_m=8.75 * FT),
        step("RemoveOpening", opening_id=OPENINGS[0].id),
        step("SetTimberGrid", x_lines=lines("x_lines")[:2] + [{"fraction": 0.5}] + lines("x_lines")[2:], y_lines=lines("y_lines")),
    ],
}


def test_step_sets_cover_every_allowed_type():
    assert {s["type"] for steps in STEP_SETS.values() for s in steps} == PROPOSAL_STEP_TYPES
    assert len(PROPOSAL_STEP_TYPES) == 12 and PROPOSAL_STEP_TYPES == set(CLASSIFICATION) - {"CreateReferenceProject", "UndoToRevision", "ApplyProposal", "ApplyAlternative"}


@pytest.mark.parametrize("name", STEP_SETS)
def test_chained_equals_sequential(name):
    steps = STEP_SETS[name]
    change = accepted(steps)
    final, results = sequential(steps)
    assert all(r.accepted for r in results) and len(results) == len(steps)
    assert content(change.candidate) == content(final)
    # Revision metadata: minted from the composite command (§5.3).
    assert change.candidate.revision_id == change.revision_id == mint("revision", P, ACTOR, APPLY, None)
    assert (change.candidate.parent_revision_id, change.candidate.created_at) == (BASE.revision_id, AT)
    assert change.operation_id == mint("operation", P, ACTOR, APPLY, None)
    assert validate_value(change.candidate.model_dump(mode="json")).valid
    # The records a step creates have the IDs §5.3 mints from that step's command ID.
    new_ids = {e.id for e in change.candidate.entities if e.kind in ("Section", "Opening")} - {e.id for e in BASE.entities}
    expected = {
        mint("entity", P, ACTOR, step_command_id(P, ACTOR, APPLY, k), {"AddSection": "section", "AddOpening": "opening"}[s["type"]])
        for k, s in enumerate(steps)
        if s["type"] in ("AddSection", "AddOpening")
    }
    assert new_ids == expected


def test_two_add_sections_get_distinct_ids():
    change = accepted([add_section("10x10 a"), add_section("10x10 b")])
    new = [e.id for e in of_kind(change.candidate, "Section") if e.nominal_label.startswith("10x10")]
    assert len(set(new)) == 2


# --- 4. all or nothing: the error names the step (pure; the service rows are below) ---------------------


@pytest.mark.parametrize("k", [0, 1, 2])
def test_failing_step_is_named(k):
    steps = [width(40 * FT), add_section(), step("SetGableRoofParameters", pitch_rad=0.5, eave_overhang_m=0.6096)]
    steps[k] = width(30.0)  # outside the supported footprint range
    rejection = rejected(steps)
    assert rejection.code == UC
    for issue in rejection.issues:
        assert issue.path.startswith(f"steps[{k}]") or f"steps[{k}]" in issue.related_paths
    assert any(f"steps[{k}].args.width_m" in i.related_paths for i in rejection.issues)


# --- 5. each step validated as sent alone (AC3-02) --------------------------------------------------------


def _envelope_path(path):
    return path in ("type", "args") or path.startswith(("args.", "args["))


def _expected(alone, k):
    """MODEL-007 §7.2 (D100) applied to the command's own rejection."""
    root = f"steps[{k}]"
    out = []
    for i in alone.issues:
        path = f"{root}.{i.path}" if _envelope_path(i.path) else i.path
        related = {f"{root}.{p}" if _envelope_path(p) else p for p in i.related_paths}
        if not path.startswith(root):
            related.add(root)
        out.append((i.code, path, related - {path}))
    return sorted(out, key=lambda t: (t[1].encode("utf-16-be"), t[0]))


NEAR = set_opening(WINDOW, offset_m=1.5 * FT + 1.5 * IN)  # clears a 3'-0" brace, not a 4'-0" one (test_walls_model)
SAME_AS_ALONE = {
    "stage 1, wrong type": [add_section(), step("SetFootprintDimensions", width_m="wide", depth_m=FOOTPRINT.depth_m)],
    "stage 1, enum": [add_section(), step("SetMemberSection", role="GIRDER", section_id=SECTIONS["8x8"].id)],
    "stage 2, dangling section": [add_section(), step("SetMemberSection", role="POST", section_id=str(uuid.UUID(int=5)))],
    "stage 2, wrong kind": [add_section(), step("SetWallAssembly", assembly_definition_id=SECTIONS["8x8"].id)],
    "stage 2, duplicate line": [add_section(), step("SetTimberGrid", x_lines=lines("x_lines") + [lines("x_lines")[1]], y_lines=lines("y_lines"))],
    "stage 2, duplicate label": [add_section(), add_section()],
    "stage 3, negative width": [add_section(), width(-1.0)],
    "stage 4, too wide": [add_section(), width(30.0)],
    "stage 4, fit from a frame step": [NEAR, step("SetFrameParameters", **(FRAME.parameters.model_dump() | {"knee_brace_leg_m": 4 * FT}))],
    "stage 4, opening overlap": [add_window(offset=9 * FT), add_window(offset=9 * FT)],
}


@pytest.mark.parametrize("name", SAME_AS_ALONE)
def test_step_errors_equal_the_command_sent_alone(name):
    steps = SAME_AS_ALONE[name]
    _, results = sequential(steps)
    alone = results[-1]
    assert len(results) == len(steps) and not alone.accepted
    rejection = rejected(steps)
    assert rejection.code == alone.rejection.code
    assert issues(rejection) == _expected(alone.rejection, len(steps) - 1)
    for issue in rejection.issues:  # D100: every detail names the step
        assert issue.path.startswith(f"steps[{len(steps) - 1}]") or f"steps[{len(steps) - 1}]" in issue.related_paths


def test_fit_error_example():
    """MODEL-007 §7.2's example: a snapshot path, with the step and its argument in related_paths."""
    rejection = rejected(SAME_AS_ALONE["stage 4, fit from a frame step"])
    found = [i for i in rejection.issues if i.code == "OPENING_CROSSES_BRACE"]
    assert found and all(i.path.startswith("entities[") for i in found)
    assert all({"steps[1]", "steps[1].args.knee_brace_leg_m"} <= set(i.related_paths) for i in found)


# --- 6. order matters (D092) ------------------------------------------------------------------------------

L0_WALL = "wall/axis-y/x3/y1-y2/level-0"


def _two_window_wall():
    """A level-0 wall with no braces and two 1'-0" windows at 1'-6" and 5'-0" (and room at 8'-6")."""
    wall = WALLS[L0_WALL]
    existing = next(o for o in OPENINGS if o.wall_id == wall.id)
    params = FRAME.parameters.model_dump() | {"knee_braces_level_1": False, "knee_braces_eave": False}
    setup = [
        step("SetFrameParameters", **params),
        step("RemoveOpening", opening_id=existing.id),
        step("AddOpening", wall_id=wall.id, opening_kind="WINDOW", width_m=1 * FT, height_m=2 * FT, sill_height_m=3 * FT, offset_m=1.5 * FT),
        step("AddOpening", wall_id=wall.id, opening_kind="WINDOW", width_m=1 * FT, height_m=2 * FT, sill_height_m=3 * FT, offset_m=5 * FT),
    ]
    candidate, results = sequential(setup, apply_command_id=str(uuid.UUID(int=1)))
    assert all(r.accepted for r in results), [r.rejection.to_dict() for r in results if not r.accepted]
    a, b = sorted((o for o in of_kind(candidate, "Opening") if o.wall_id == wall.id), key=lambda o: o.offset_m)
    return candidate, a, b


def test_order_matters():
    base, a, b = _two_window_wall()
    swap = [set_opening(a, offset_m=b.offset_m), set_opening(b, offset_m=a.offset_m)]
    for steps in (swap, swap[::-1]):
        rejection = rejected(steps, base)
        assert {i.code for i in rejection.issues} == {"OPENINGS_OVERLAP"}
        assert all(i.path.startswith("steps[0]") or "steps[0]" in i.related_paths for i in rejection.issues)
    through_free = [set_opening(a, offset_m=8.5 * FT), set_opening(b, offset_m=a.offset_m), set_opening(a, offset_m=b.offset_m)]
    change = accepted(through_free, base)
    moved = {o.id: o.offset_m for o in of_kind(change.candidate, "Opening")}
    assert (moved[a.id], moved[b.id]) == (b.offset_m, a.offset_m)


# --- 7. checks 1–5 (§5.4) -------------------------------------------------------------------------------


def test_unknown_and_foreign_proposals():
    steps = [width(40 * FT)]
    expected = [("DANGLING_REFERENCE", "args.proposal_id", set())]
    assert issues(propose(BASE, apply_cmd(), actor_id=ACTOR, at=AT).rejection) == expected  # no proposal given
    other = proposal(steps, proposal_id=str(uuid.UUID(int=9)))
    assert issues(propose(BASE, apply_cmd(), actor_id=ACTOR, at=AT, proposal=other).rejection) == expected
    foreign = rejected(steps, project_id=P2)
    assert foreign.code == VF and issues(foreign) == expected


@pytest.mark.parametrize("why", ["applied", "rejected", "superseded", "outcome no_change", "outcome invalid"])
def test_closed_proposal(why):
    """D093: each of these makes the source report the proposal closed (is_open false)."""
    rejection = rejected([width(40 * FT)], is_open=False)
    assert rejection.code == VF and issues(rejection) == [("PROPOSAL_NOT_OPEN", "args.proposal_id", set())]


def test_stale_proposal_is_a_revision_conflict():
    later = propose(BASE, {**apply_cmd(), "type": "AddSection", "args": add_section()["args"]}, actor_id=ACTOR, at=AT).change.candidate
    stale = ProposalInput(PROP, P, BASE.revision_id, True, [width(40 * FT)])  # made on BASE, applied on its child
    result = propose(later, apply_cmd(later), actor_id=ACTOR, at=AT, proposal=stale)
    assert (result.rejection.code, result.rejection.issues) == ("REVISION_CONFLICT", ())


@pytest.mark.parametrize("count", [0, PROPOSAL_MAX_STEPS + 1])
def test_step_count(count):
    rejection = rejected([add_section(f"s-{k}") for k in range(count)])
    assert rejection.code == UC and [(i.code, i.path, i.value) for i in rejection.issues] == [("PROPOSAL_STEP_COUNT", "steps", count)]


def test_twenty_steps_are_accepted():
    """D092's sizing case: one SetOpening per opening (20 on Reference House 001 v3)."""
    steps = [set_opening(o, offset_m=o.offset_m + 0.05) for o in OPENINGS]
    assert len(steps) == PROPOSAL_MAX_STEPS
    change = accepted(steps)
    assert len(change.steps) == 20 and not change.is_noop


@pytest.mark.parametrize(
    "bad, code, value",
    [
        (step("CreateReferenceProject"), "PROPOSAL_STEP_NOT_ALLOWED", "CreateReferenceProject"),
        (step("UndoToRevision", target_revision_id=BASE.revision_id), "PROPOSAL_STEP_NOT_ALLOWED", "UndoToRevision"),
        (step("ApplyProposal", proposal_id=PROP), "PROPOSAL_STEP_NOT_ALLOWED", "ApplyProposal"),
        (step("SetWallHeight", height_m=3.0), "INVALID_ENUM", "SetWallHeight"),
    ],
)
def test_step_types(bad, code, value):
    rejection = rejected([add_section(), bad, width(40 * FT)])
    assert rejection.code == VF and [(i.code, i.path, i.value) for i in rejection.issues] == [(code, "steps[1].type", value)]


@pytest.mark.parametrize(
    "bad, code, path",
    [
        ("not a step", "WRONG_TYPE", "steps[1]"),
        ({"args": {}}, "MISSING_FIELD", "steps[1].type"),
        ({"type": "AddSection"}, "MISSING_FIELD", "steps[1].args"),
        ({**add_section("x"), "command_id": APPLY}, "UNKNOWN_FIELD", "steps[1].command_id"),  # the envelope is the server's
        (step("AddSection", nominal_label="x", actual_width_m=0.2), "MISSING_FIELD", "steps[1].args.actual_depth_m"),
    ],
)
def test_malformed_steps(bad, code, path):
    rejection = rejected([add_section(), bad])
    assert rejection.code == VF and [(i.code, i.path) for i in rejection.issues] == [(code, path)]


def test_checks_run_in_order():
    """Checks 1–5 run before any step, in order: an earlier check hides later failures."""
    bad_steps = [step("UndoToRevision", target_revision_id=BASE.revision_id)] * 25
    assert issues(rejected(bad_steps, is_open=False))[0][0] == "PROPOSAL_NOT_OPEN"
    assert issues(rejected(bad_steps))[0][0] == "PROPOSAL_STEP_COUNT"
    # The parse of step 1 fails before step 0 (which would fail) runs.
    assert issues(rejected([width(30.0), step("UndoToRevision", target_revision_id=BASE.revision_id)]))[0][0] == "PROPOSAL_STEP_NOT_ALLOWED"


# --- 8. step references (D101) ---------------------------------------------------------------------------


def test_ten_by_ten_posts():
    steps = [add_section(), step("SetMemberSection", role="POST", section_id={"created_by_step": 0})]
    change = accepted(steps)
    new_section = mint("entity", P, ACTOR, step_command_id(P, ACTOR, APPLY, 0), "section")
    posts = [m for m in of_kind(change.candidate, "TimberMember") if m.member_role == "POST"]
    assert len(posts) == 24 and {m.section_id for m in posts} == {new_section}
    assert change.steps[1]["args"] == {"role": "POST", "section_id": {"created_by_step": 0}}  # as stored


def test_references_to_an_added_opening():
    add = add_window()
    set_ref = step("SetOpening", opening_id={"created_by_step": 0}, width_m=1 * FT, height_m=1 * FT, sill_height_m=6 * FT, offset_m=9.25 * FT)
    change = accepted([add, set_ref])
    new_id = mint("entity", P, ACTOR, step_command_id(P, ACTOR, APPLY, 0), "opening")
    assert next(o for o in of_kind(change.candidate, "Opening") if o.id == new_id).offset_m == 9.25 * FT
    # Added then removed inside the proposal: no opening is added, and the steps are listed.
    change = accepted([add, step("RemoveOpening", opening_id={"created_by_step": 0})])
    assert change.is_noop and change.changes == () and [s["is_noop"] for s in change.steps] == [False, False]


@pytest.mark.parametrize(
    "steps, k, j, related",
    [
        ([step("SetMemberSection", role="POST", section_id={"created_by_step": 0})], 0, 0, {"steps[0]"}),  # itself
        ([step("SetMemberSection", role="POST", section_id={"created_by_step": 1}), add_section()], 0, 1, {"steps[1]"}),  # later
        ([add_section(), step("SetMemberSection", role="POST", section_id={"created_by_step": 7})], 1, 7, set()),  # past the end
        ([width(40 * FT), step("SetMemberSection", role="POST", section_id={"created_by_step": 0})], 1, 0, {"steps[0]"}),  # creates nothing
        ([add_window(), step("RemoveOpening", opening_id={"created_by_step": 0}), step("RemoveOpening", opening_id={"created_by_step": 1})], 2, 1, {"steps[1]"}),
    ],
)
def test_invalid_step_references(steps, k, j, related):
    rejection = rejected(steps)
    assert rejection.code == VF
    field = next(name for name, value in steps[k]["args"].items() if isinstance(value, dict))
    assert [(i.code, i.path, i.value, set(i.related_paths)) for i in rejection.issues] == [
        ("INVALID_STEP_REFERENCE", f"steps[{k}].args.{field}", j, related)
    ]


def test_reference_errors_are_the_commands_own():
    # Wrong kind: an AddSection's record as a wall.
    wrong = [add_section(), step("AddOpening", wall_id={"created_by_step": 0}, opening_kind="WINDOW", width_m=1 * FT, height_m=1 * FT, sill_height_m=6 * FT, offset_m=9 * FT)]
    assert issues(rejected(wrong)) == [("WRONG_REFERENCE_KIND", "steps[1].args.wall_id", set())]
    assert issues(rejected(wrong)) == _expected(sequential(wrong)[1][-1].rejection, 1)
    # Removed in between.
    gone = [add_window(), step("RemoveOpening", opening_id={"created_by_step": 0}), step("SetOpening", opening_id={"created_by_step": 0}, width_m=1 * FT, height_m=1 * FT, sill_height_m=6 * FT, offset_m=9 * FT)]
    assert issues(rejected(gone)) == [("DANGLING_REFERENCE", "steps[2].args.opening_id", set())]


@pytest.mark.parametrize(
    "ref, code, path",
    [
        ({"created_by_step": 0, "x": 1}, "UNKNOWN_FIELD", "steps[1].args.section_id.x"),
        ({"created_by_step": -1}, "INTEGER_OUT_OF_RANGE", "steps[1].args.section_id.created_by_step"),
        ({"created_by_step": 0.5}, "INTEGER_OUT_OF_RANGE", "steps[1].args.section_id.created_by_step"),
        ({"created_by_step": "0"}, "WRONG_TYPE", "steps[1].args.section_id.created_by_step"),
        ({}, "MISSING_FIELD", "steps[1].args.section_id.created_by_step"),
        ("10x10", "INVALID_UUID", "steps[1].args.section_id"),
    ],
)
def test_malformed_references(ref, code, path):
    rejection = rejected([add_section(), step("SetMemberSection", role="POST", section_id=ref)])
    assert rejection.code == VF and [(i.code, i.path) for i in rejection.issues] == [(code, path)]


def test_grid_line_added_by_an_earlier_step():
    """D042: grid line IDs are not records; a later step may name x4, which an earlier step added."""
    added = lines("x_lines")[:2] + [{"fraction": 0.5}] + lines("x_lines")[2:]
    named = lines("x_lines")[:2] + [{"id": "x4", "fraction": 0.5}] + lines("x_lines")[2:]
    change = accepted([step("SetTimberGrid", x_lines=added, y_lines=lines("y_lines")), step("SetTimberGrid", x_lines=named, y_lines=lines("y_lines"))])
    assert [line.id for line in of_kind(change.candidate, "TimberGrid")[0].x_lines] == ["x0", "x1", "x4", "x2", "x3"]
    assert [s["is_noop"] for s in change.steps] == [False, True]
    unknown = lines("x_lines")[:2] + [{"id": "x5", "fraction": 0.5}] + lines("x_lines")[2:]
    rejection = rejected([step("SetTimberGrid", x_lines=added, y_lines=lines("y_lines")), step("SetTimberGrid", x_lines=unknown, y_lines=lines("y_lines"))])
    assert issues(rejection) == [("DANGLING_REFERENCE", "steps[1].args.x_lines[2].id", set())]


def test_removed_and_re_added_key_gets_new_ids():
    """§5.3: D041 applies per step, so a generation key removed and re-added is minted anew."""
    mid = lines("x_lines")[2]
    without = [line for line in lines("x_lines") if line["id"] != mid["id"]]
    readd = sorted([*without, {"fraction": mid["fraction"]}], key=lambda line: line["fraction"])
    change = accepted([step("SetTimberGrid", x_lines=without, y_lines=lines("y_lines")), step("SetTimberGrid", x_lines=readd, y_lines=lines("y_lines"))])
    assert not change.is_noop
    # Measured in the draft: 92 members and 8 walls get new IDs (the line comes back as x4).
    assert (len(change.members.added), len(change.members.removed)) == (92, 92)
    assert (len(change.walls.added), len(change.walls.removed)) == (8, 8)
    assert [line.id for line in of_kind(change.candidate, "TimberGrid")[0].x_lines] == ["x0", "x1", "x4", "x3"]


# --- 11. no-ops (D045) -----------------------------------------------------------------------------------


def test_cancelling_steps_are_a_noop():
    moved, back = set_opening(WINDOW, offset_m=WINDOW.offset_m + 0.1), set_opening(WINDOW)
    change = accepted([moved, back])
    assert change.is_noop and change.changes == () and not change.confirmation_required
    assert [s["is_noop"] for s in change.steps] == [False, False]
    preview = change.to_preview_dict()
    assert preview["revision_id"] is None and preview["members"] == {"added": [], "removed": [], "updated": []}


def test_noop_step_inside_a_changing_proposal():
    change = accepted([set_opening(WINDOW), set_opening(WINDOW, offset_m=WINDOW.offset_m + 0.1)])
    assert [s["is_noop"] for s in change.steps] == [True, False] and not change.is_noop


# --- preview fields (pure part of 9) ---------------------------------------------------------------------


def test_preview_fields():
    steps = [add_section(), step("SetMemberSection", role="POST", section_id={"created_by_step": 0}), set_opening(WINDOW, offset_m=WINDOW.offset_m + 0.1)]
    change = accepted(steps)
    preview = change.to_preview_dict()
    assert (preview["classification"], preview["classification_version"], preview["confirmation_required"]) == ("consequential", CLASSIFICATION_VERSION, True)
    assert [w["code"] for w in preview["warnings"]] == ["PRELIMINARY_UNVERIFIED", AI_WARNING]
    assert preview["warnings"][1]["message"] == "This proposal was written by an AI. Its explanation has not been checked; the listed changes are what the server computed."
    assert preview["steps"] == [
        {"type": "AddSection", "args": steps[0]["args"], "classification": "routine", "is_noop": False},
        {"type": "SetMemberSection", "args": steps[1]["args"], "classification": "consequential", "is_noop": False},
        {"type": "SetOpening", "args": steps[2]["args"], "classification": "routine", "is_noop": False},
    ]
    # The combined diff compares the base with the final candidate.
    final, _ = sequential(steps)
    from homedesign.model.commands.propose import _diff

    changes, diffs = _diff(BASE.model_dump(mode="json"), change.candidate.model_dump(mode="json"))
    assert change.changes == changes and change.members == diffs["TimberMember"] and change.wall_framing == diffs["WallFramingPiece"]
    assert len(change.members.updated) == 24  # every post
    # Other commands: steps is null, warnings unchanged.
    other = propose(BASE, {**apply_cmd(), "type": "AddSection", "args": add_section()["args"]}, actor_id=ACTOR, at=AT).change.to_preview_dict()
    assert other["steps"] is None and [w["code"] for w in other["warnings"]] == ["PRELIMINARY_UNVERIFIED"]


def test_run_steps_is_the_shared_validation_function():
    """§5.2: AI-001 decides validity with run_steps on the head; ApplyProposal's candidate is its C(n)."""
    steps = STEP_SETS["section, posts, width"]
    ran = run_steps(BASE, steps, apply_command_id=APPLY, actor_id=ACTOR, at=AT)
    assert ran.accepted and [s.type for s in ran.steps] == [s["type"] for s in steps]
    assert content(ran.candidate) == content(accepted(steps).candidate)
    bad = run_steps(BASE, [*steps, width(30.0)], apply_command_id=APPLY, actor_id=ACTOR, at=AT)
    assert not bad.accepted and len(bad.steps) == 3 and bad.candidate is None


def test_deterministic():
    steps = STEP_SETS["assembly, openings, grid"]
    first, second = accepted(steps), accepted(copy.deepcopy(steps))
    assert content(first.candidate) == content(second.candidate) and first.to_preview_dict() == second.to_preview_dict()
    other_actor = propose(BASE, apply_cmd(), actor_id=ACTOR_B, at=AT, proposal=proposal(steps)).change
    assert other_actor.revision_id != first.revision_id


# --- 17. robustness ------------------------------------------------------------------------------------

any_json = st.recursive(
    st.none() | st.booleans() | st.integers(-5, 30) | st.floats(allow_nan=True, allow_infinity=True) | st.text(max_size=6),
    lambda c: st.lists(c, max_size=3) | st.dictionaries(st.text(max_size=6), c, max_size=3),
    max_leaves=8,
)
numbers = st.one_of(st.floats(-1, 30, allow_nan=False), st.integers(-2, 30), st.sampled_from([FOOTPRINT.width_m, 40 * FT, float("nan")]))
ids = st.sampled_from([o.id for o in OPENINGS[:4]] + [SECTIONS["8x8"].id, STUD.id, WALLS[L1_WALL].id, str(uuid.UUID(int=3)), "nope"])
refs = st.builds(lambda j: {"created_by_step": j}, st.integers(-1, 26)) | ids
random_steps = st.one_of(
    st.builds(lambda w, d: step("SetFootprintDimensions", width_m=w, depth_m=d), numbers, numbers),
    st.builds(lambda f: step("SetTimberGrid", x_lines=lines("x_lines")[:2] + [{"fraction": f}] + lines("x_lines")[2:], y_lines=lines("y_lines")), st.floats(-0.5, 1.5)),
    st.builds(lambda label, w: step("AddSection", nominal_label=label, actual_width_m=w, actual_depth_m=0.2), st.sampled_from(["a", "b", "8x8"]), numbers),
    st.builds(lambda r: step("SetMemberSection", role="POST", section_id=r), refs),
    st.builds(lambda r, o: step("SetOpening", opening_id=r, width_m=1 * FT, height_m=1 * FT, sill_height_m=6 * FT, offset_m=o), refs, numbers),
    st.builds(lambda r, o: step("AddOpening", wall_id=r, opening_kind="WINDOW", width_m=1 * FT, height_m=1 * FT, sill_height_m=6 * FT, offset_m=o), refs, numbers),
    st.builds(lambda r: step("RemoveOpening", opening_id=r), refs),
    st.builds(lambda r: step("SetWallAssembly", assembly_definition_id=r), refs),
    st.builds(lambda t: {"type": t, "args": {}}, st.sampled_from(["UndoToRevision", "CreateReferenceProject", "ApplyProposal", "Nope"])),
    any_json,
)


@settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large])
@given(st.lists(random_steps, max_size=25), st.booleans())
def test_random_step_lists_never_raise(steps, is_open):
    result = apply(steps, is_open=is_open)
    if result.accepted:
        assert validate_value(result.change.candidate.model_dump(mode="json")).valid
        assert 1 <= len(steps) <= PROPOSAL_MAX_STEPS and is_open
        json.dumps(result.change.to_preview_dict(), allow_nan=False)
    else:
        rejection = result.rejection
        assert rejection.code in (VF, UC)
        for issue in rejection.issues:
            assert codes.CATALOG[issue.code].top_level_code == rejection.code
            assert issue.path.startswith("steps") or issue.path == "args.proposal_id" or any(p.startswith("steps[") for p in issue.related_paths)
        json.dumps(rejection.to_dict(), allow_nan=False)


# --- service tests (MemoryProposalSource; both stores) --------------------------------------------------


@pytest.fixture(params=["memory-source", "store-source"])
def source(request):
    """API-002 §14 item 18: MODEL-007's ApplyProposal tests pass with either step source."""
    return request.param


class Setup:
    def __init__(self, store, source="memory-source", proposals=True):
        if not proposals:
            self.source = None
        else:
            self.source = MemoryProposalSource() if source == "memory-source" else StoreSource(store)
        self.svc = ProjectService(store, token_key=KEY, proposals=self.source)
        self.created = create(self.svc)
        self.pid = self.created.project_id

    def head(self):
        return head(self.svc, self.pid)

    def add(self, steps, *, is_open=True, base=None, proposal_id=None):
        proposal_id = proposal_id or str(uuid.uuid4())
        self.source.add(proposal_id, self.pid, base or self.svc.get_project(self.pid)["head_revision_id"], steps, is_open=is_open)
        return proposal_id

    def command(self, proposal_id, command_id=None):
        return apply_cmd(self.head(), proposal_id=proposal_id, command_id=command_id or str(uuid.uuid4()))

    def counts(self):
        return len(self.svc.list_revisions(self.pid)), len(self.svc.list_operations(self.pid)), self.svc.get_project(self.pid)["head_revision_id"]


def three_steps(s: Setup):
    window = next(o for o in of_kind(s.head(), "Opening") if o.wall_id == next(w.id for w in of_kind(s.head(), "Wall") if w.generation_key == L1_WALL))
    return [add_section(), step("SetMemberSection", role="POST", section_id={"created_by_step": 0}), set_opening(window, offset_m=window.offset_m + 0.1)]


def test_one_revision_one_operation(store, source):
    """§11 item 3 (AC3-03)."""
    s = Setup(store, source)
    prop = s.add(three_steps(s))
    command = s.command(prop)
    preview = s.svc.preview(s.pid, command, actor_id=ACTOR, now=T0)
    result = s.svc.commit(s.pid, command, preview.preview_token, actor_id=ACTOR, now=at(1))
    assert (result.http_status, result.sequence, result.parent_revision_id) == (201, 2, s.created.revision_id)
    assert result.revision_id == preview.body["revision_id"] == preview.change.revision_id
    assert result.operation_id == preview.change.operation_id
    ops = s.svc.list_operations(s.pid)
    assert [o.result for o in ops] == ["committed", "committed"]
    assert (ops[-1].command_type, ops[-1].command, ops[-1].classification, ops[-1].classification_version) == ("ApplyProposal", command, "consequential", CLASSIFICATION_VERSION)
    assert [r["command_type"] for r in s.svc.list_revisions(s.pid)][-1] == "ApplyProposal"
    stored = s.svc.get_revision(s.pid, result.revision_id)
    assert content(stored) == content(preview.change.candidate)  # exactly the previewed IDs
    assert {e.id for e in stored.entities} == {e.id for e in preview.change.candidate.entities}


@pytest.mark.parametrize("k", [0, 1, 2])
def test_all_or_nothing(store, k, source):
    """§11 item 4 (AC3-03): a failing first, middle, or last step leaves only a rejected audit row."""
    s = Setup(store, source)
    steps = [three_steps(s)[2], add_section(), width(40 * FT)]
    steps[k] = width(30.0)
    prop = s.add(steps)
    before = s.counts()
    with pytest.raises(CommandRejected) as preview_error:
        s.svc.preview(s.pid, s.command(prop), actor_id=ACTOR, now=T0)
    assert s.counts() == before
    with pytest.raises(CommandRejected) as commit_error:
        s.svc.commit(s.pid, s.command(prop), None, actor_id=ACTOR, now=T0)
    revisions, operations, head_id = s.counts()
    assert (revisions, head_id) == (before[0], before[2]) and operations == before[1] + 1
    assert s.svc.list_operations(s.pid)[-1].result == "rejected"
    for error in (preview_error.value, commit_error.value):
        assert error.result.code == UC
        assert all(i.path.startswith(f"steps[{k}]") or f"steps[{k}]" in i.related_paths for i in error.result.issues)


def test_stale_proposal_through_the_service(store, source):
    s = Setup(store, source)
    prop = s.add([width(40 * FT)])
    s.svc.commit(s.pid, {**s.command(prop), "type": "AddSection", "args": add_section()["args"]}, actor_id=ACTOR, now=T0)
    with pytest.raises(RevisionConflict):
        s.svc.preview(s.pid, s.command(prop), actor_id=ACTOR, now=T0)  # base is the head; the proposal's is not
    with pytest.raises(RevisionConflict):
        s.svc.commit(s.pid, s.command(prop), None, actor_id=ACTOR, now=T0)


def test_always_consequential(store, source):
    """§11 item 10 (AC3-03): 19 routine RemoveOpening steps still commit only with the token (D047)."""
    s = Setup(store, source)
    windows = [o for o in of_kind(s.head(), "Opening") if o.opening_kind == "WINDOW"]
    assert len(windows) == 19
    prop = s.add([step("RemoveOpening", opening_id=o.id) for o in windows])
    command = s.command(prop)
    preview = s.svc.preview(s.pid, command, actor_id=ACTOR, now=T0)
    assert {st["classification"] for st in preview.body["steps"]} == {"routine"}
    assert preview.body["classification"] == "consequential" and preview.body["confirmation_required"]
    with pytest.raises(PreviewRequired):
        s.svc.commit(s.pid, command, None, actor_id=ACTOR, now=at(1))
    with pytest.raises(PreviewExpired):
        s.svc.commit(s.pid, command, preview.preview_token, actor_id=ACTOR, now=at(16))
    with pytest.raises(PreviewInvalid):
        s.svc.commit(s.pid, command, preview.preview_token[:-2] + "AA", actor_id=ACTOR, now=at(1))
    other_prop = s.add([step("RemoveOpening", opening_id=o.id) for o in windows])
    with pytest.raises(PreviewInvalid):  # the token binds proposal_id through command_hash
        s.svc.commit(s.pid, command | {"args": {"proposal_id": other_prop}}, preview.preview_token, actor_id=ACTOR, now=at(1))
    with pytest.raises(PreviewInvalid):
        s.svc.commit(s.pid, command, preview.preview_token, actor_id=ACTOR_B, now=at(1))
    assert s.svc.commit(s.pid, command, preview.preview_token, actor_id=ACTOR, now=at(2)).http_status == 201


def test_noop_proposal_commits_as_noop(store, source):
    s = Setup(store, source)
    window = three_steps(s)[2]
    back = copy.deepcopy(window)
    back["args"]["offset_m"] -= 0.1
    prop = s.add([window, back])
    command = s.command(prop)
    preview = s.svc.preview(s.pid, command, actor_id=ACTOR, now=T0)
    assert preview.body["is_noop"] and preview.body["revision_id"] is None and preview.impacted_artifacts == []
    result = s.svc.commit(s.pid, command, None, actor_id=ACTOR, now=T0)  # D045: no confirmation for a no-op
    assert (result.http_status, result.is_noop, result.revision_id) == (200, True, s.created.revision_id)
    assert s.svc.list_operations(s.pid)[-1].result == "noop" and len(s.svc.list_revisions(s.pid)) == 1


def test_undo_reverts_an_applied_proposal(store, source):
    """§11 item 12 (AC3-05)."""
    s = Setup(store, source)
    prop = s.add(three_steps(s))
    command = s.command(prop)
    s.svc.commit(s.pid, command, s.svc.preview(s.pid, command, actor_id=ACTOR, now=T0).preview_token, actor_id=ACTOR, now=T0)
    undo = {**apply_cmd(s.head(), command_id=str(uuid.uuid4())), "type": "UndoToRevision", "args": {"target_revision_id": s.created.revision_id}}
    result = s.svc.commit(s.pid, undo, s.svc.preview(s.pid, undo, actor_id=ACTOR, now=at(1)).preview_token, actor_id=ACTOR, now=at(1))
    assert result.sequence == 3
    assert content(s.svc.get_revision(s.pid, result.revision_id)) == content(s.svc.get_revision(s.pid, s.created.revision_id))


def test_replay_with_the_same_source(store):
    """§11 item 13 (AC-09). A test source outside the store: replaying into a fresh store needs the
    proposals as they were before they were applied, which the store's own records no longer are."""
    s = Setup(store)
    first = s.add(three_steps(s))
    command = s.command(first)
    s.svc.commit(s.pid, command, s.svc.preview(s.pid, command, actor_id=ACTOR, now=at(1)).preview_token, actor_id=ACTOR, now=at(1))
    second = s.add([width(40 * FT), step("SetMemberSection", role="BEAM", section_id=SECTIONS_OF(s)["8x12"])])
    command = s.command(second)
    s.svc.commit(s.pid, command, s.svc.preview(s.pid, command, actor_id=ACTOR, now=at(2)).preview_token, actor_id=ACTOR, now=at(2))
    original = [(r["revision_id"], snapshot_fingerprint(s.svc.get_revision(s.pid, r["revision_id"]))) for r in s.svc.list_revisions(s.pid)]

    fresh = ProjectService(MemoryStore(), token_key=KEY, project_id_factory=lambda: s.pid, proposals=s.source)
    for op in s.svc.list_operations(s.pid):
        if op.command_type == "CreateReferenceProject":
            fresh.create_project(op.command, actor_id=op.actor_id, now=op.created_at)
        else:
            token = fresh.preview(s.pid, op.command, actor_id=op.actor_id, now=op.created_at).preview_token
            fresh.commit(s.pid, op.command, token, actor_id=op.actor_id, now=op.created_at)
    replayed = [(r["revision_id"], snapshot_fingerprint(fresh.get_revision(s.pid, r["revision_id"]))) for r in fresh.list_revisions(s.pid)]
    assert replayed == original and len(original) == 3


def SECTIONS_OF(s: Setup):
    return {e.nominal_label: e.id for e in of_kind(s.head(), "Section")}


def test_idempotent_retry_does_not_reread_the_proposal(store, source):
    """§11 item 14: the retry replays before the proposal is read, so closing it changes nothing."""
    s = Setup(store, source)
    prop = s.add(three_steps(s))
    command = s.command(prop)
    first = s.svc.commit(s.pid, command, s.svc.preview(s.pid, command, actor_id=ACTOR, now=T0).preview_token, actor_id=ACTOR, now=T0)
    s.source.close(prop)

    class Exploding:
        def get(self, *a):
            raise AssertionError("the proposal was read again")

    s.svc.proposals = Exploding()
    retry = s.svc.commit(s.pid, command, None, actor_id=ACTOR, now=at(30))
    assert retry.http_status == 200 and retry.body() == first.body() | {"replayed": True}


def test_closed_proposal_through_the_service(store, source):
    s = Setup(store, source)
    prop = s.add([width(40 * FT)], is_open=False)
    with pytest.raises(CommandRejected) as error:
        s.svc.preview(s.pid, s.command(prop), actor_id=ACTOR, now=T0)
    assert issues(error.value.result) == [("PROPOSAL_NOT_OPEN", "args.proposal_id", set())]


def test_no_source_is_dangling(store):
    """§11 item 15: without a step source no proposal exists (D099)."""
    s = Setup(store, proposals=False)
    for call in (
        lambda c: s.svc.preview(s.pid, c, actor_id=ACTOR, now=T0),
        lambda c: s.svc.commit(s.pid, c, None, actor_id=ACTOR, now=T0),
    ):
        with pytest.raises(CommandRejected) as error:
            call(s.command(PROP))
        assert issues(error.value.result) == [("DANGLING_REFERENCE", "args.proposal_id", set())]


def test_other_projects_proposal_through_the_service(store, source):
    s = Setup(store, source)
    other = create(s.svc).project_id
    prop = str(uuid.uuid4())
    s.source.add(prop, other, s.svc.get_project(other)["head_revision_id"], [width(40 * FT)])
    with pytest.raises(CommandRejected) as error:
        s.svc.preview(s.pid, s.command(prop), actor_id=ACTOR, now=T0)
    assert issues(error.value.result) == [("DANGLING_REFERENCE", "args.proposal_id", set())]


def test_classification_recorded_everywhere(store, source):
    """§11 item 16: every preview and commit records the current table, the 14 commands too (ALT-001 §7: vs04-change-classes-1)."""
    s = Setup(store, source)
    routine = {**apply_cmd(s.head(), command_id=str(uuid.uuid4())), "type": "AddSection", "args": add_section()["args"]}
    assert s.svc.preview(s.pid, routine, actor_id=ACTOR, now=T0).body["classification_version"] == CLASSIFICATION_VERSION == "vs04-change-classes-1"
    s.svc.commit(s.pid, routine, None, actor_id=ACTOR, now=T0)
    assert {o.classification_version for o in s.svc.list_operations(s.pid)} == {CLASSIFICATION_VERSION}


def test_impact_is_exact_over_the_proposal():
    """§11 item 9 (AC3-04, AC2-04): impacted_artifacts is exactly the artifacts whose payloads differ."""
    from homedesign.model.canonical import fingerprint
    from test_impact import TYPES, envelopes, house

    svc, pid = house(MemoryStore())
    svc.proposals = source = MemoryProposalSource()
    snapshot = head(svc, pid)
    window = next(o for o in of_kind(snapshot, "Opening") if o.wall_id == next(w.id for w in of_kind(snapshot, "Wall") if w.generation_key == L1_WALL))
    for steps, expected in (
        # ANL-001: the checks read the posts' sections and the Level 1 walls' framing volumes (the offset moves a buck's length in its last bit).
        # ENV-001: the posts' volume changes the carbon; the offset changes no summed framing volume on this house.
        ([add_section(), step("SetMemberSection", role="POST", section_id={"created_by_step": 0})], ["embodied_carbon", "mesh3d", "preliminary_estimate", "structural_checks", "timber_schedule"]),
        ([set_opening(window, offset_m=window.offset_m + 2 * IN), add_section("unused")], ["assembly_schedule", "mesh3d", "plan2d", "structural_checks"]),
    ):
        base = svc.get_project(pid)["head_revision_id"]
        prop = str(uuid.uuid4())
        source.add(prop, pid, base, steps)
        command = apply_cmd(head(svc, pid), proposal_id=prop, command_id=str(uuid.uuid4()))
        before = envelopes(svc, pid, base, at(0.9))
        preview = svc.preview(pid, command, actor_id=ACTOR, now=at(1))
        result = svc.commit(pid, command, preview.preview_token, actor_id=ACTOR, now=at(1))
        after = envelopes(svc, pid, result.revision_id, at(2))
        changed = sorted(kind for kind in TYPES if fingerprint(before[kind]["payload"]) != fingerprint(after[kind]["payload"]))
        assert preview.impacted_artifacts == changed == expected


# --- through the API (§11 items 9 and 15) ---------------------------------------------------------------


@pytest.fixture
def api():
    return make_api(MemoryStore())


def test_api_without_source(api):
    pid = api.create()
    command = api.command(pid, "ApplyProposal", {"proposal_id": PROP})
    for response in (api.preview(pid, command), api.commit(pid, command)):
        assert response.status_code == 422
        assert response.json()["error"]["details"] == [{"path": "args.proposal_id", "code": "DANGLING_REFERENCE", "value": PROP}]


def test_api_preview_conforms(api):
    pid = api.create()
    source = MemoryProposalSource()
    api.service.proposals = source
    base = api.snapshot(pid)
    source.add(PROP, pid, base["revision_id"], [add_section(), step("SetMemberSection", role="POST", section_id={"created_by_step": 0})])
    command = api.command(pid, "ApplyProposal", {"proposal_id": PROP})
    response = api.preview(pid, command)
    assert response.status_code == 200
    body = response.json()
    conforms("PreviewResponse", body)
    assert body["steps"][1]["args"] == {"role": "POST", "section_id": {"created_by_step": 0}}
    assert [w["code"] for w in body["warnings"]] == ["PRELIMINARY_UNVERIFIED", AI_WARNING]
    committed = api.commit(pid, command, body["preview_token"])
    assert committed.status_code == 201 and committed.json()["revision_id"] == body["revision_id"]
    width_preview = api.preview(pid, api.width(pid, 40 * FT)).json()
    assert width_preview["steps"] is None
