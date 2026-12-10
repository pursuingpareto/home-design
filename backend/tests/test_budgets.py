"""TEST-002 §8, TEST-003 §8, D063, and D090: payload size and time budgets.

**Sizes:** each payload's RFC 8785 canonical bytes are at most 256 KiB for Reference House 001 v3 and at most
2,000,000 bytes for the largest cases, each with both wall assemblies (D090: the stud infill house is gated):
D063's largest frame (TIMBER-002 §5.3) and D090's named largest case for walls (`conftest.largest_wall_case`). The
named wall case is a named case, not a bound: openings have no bounds beyond the fit (D077). Canonical bytes do
not depend on the server's JSON settings or on compression, so the check has no tolerance. The largest frame's
bytes differ slightly between machines (TEST-003 §4); CI's are the gated ones.

**Times:** through the service, in-process, with the in-memory store, the median of 5 runs and no retries: a
reference-house width preview within 1 s and `SetOpening` preview within 1 s; on D063's largest frame, a width
preview and a commit that derives every artifact (six since ANL-001), each within 5 s; on the named wall case, a `SetWallAssembly`
preview within 5 s. The named wall case's width preview and commit are printed, not gated (TEST-003 item 13: they
measured over half their ceilings in CI, so the gates stay on the largest frame and keep D063's headroom). The
browser ceilings are in `frontend/e2e/connections.spec.ts` (D063) and `frontend/e2e/walls.spec.ts` (D090).

**Proposals (TEST-004 §8):** proposal records at D105's bounds, `ApplyProposal` previews, and candidate views' payloads at
D063's ceilings; the largest list page (100 summaries of 2,000 U+0001 characters) at 2 MB (D122); the server's create,
preview, views, and commit of a 20-step proposal on the reference house at 10 s each (D121), with the worst create
printed; and the same on the large named cases printed, never gated (D125). The browser's Approve ceiling is in
`frontend/e2e/proposals.spec.ts` (D123).

The ceilings catch regressions; they are not targets to tune toward. If a CI measurement exceeds half its
ceiling, report it to the product owner rather than raising the ceiling (D063). Every check prints its
measurement, also without `-s`, and a failure names it.
"""

from __future__ import annotations

import statistics
import time
import uuid
from typing import Any, Callable

import pytest

from api_support import FULL_PRICES, book
from conftest import FIXTURE, STUD_INFILL, largest_doc, largest_wall_case, with_assembly
from homedesign.assemblies.schedule import build_assembly_schedule, select_assembly_schedule
from homedesign.estimating import build_estimate, price_table
from homedesign.geometry import build_mesh3d, build_plan2d, select_mesh3d, select_plan2d
from homedesign.model.canonical import snapshot_fingerprint
from homedesign.model.jcs import canonical_json
from homedesign.model.schema import Snapshot
from homedesign.project import MemoryStore, ProjectService
from homedesign.project.store import ProjectRow, RevisionRow
from homedesign.timber.schedule import build_schedule, select_schedule
from test_project import ACTOR, KEY, T0, at, create, envelope, head

REFERENCE_HOUSE_CEILING = 262_144  # 256 KiB
LARGEST_CASE_CEILING = 2_000_000


def _complete_book(schedule: dict[str, Any], assemblies: dict[str, Any]) -> dict[str, Any]:
    """A stored price-book row pricing every line's material and labor, with an allowance excluded, so the estimate is
    complete and carries every amount, its largest form (EST-002 §12.2)."""
    keys = [f"timber.{a['role']}.{a['nominal_section']}" for a in schedule["aggregates"]]
    keys += sorted({f"connection.{a['connection_type']}" for a in schedule["connection_aggregates"]})
    keys += [f"assembly.{a['assembly_label']}.{a['layer']}" for a in assemblies["layer_aggregates"]]
    keys += [f"wallframing.{a['piece_kind']}.{a['nominal_section']}" for a in assemblies["framing_aggregates"]]
    unit = lambda key: "each" if key.startswith("connection.") else "m2" if key.startswith("assembly.") else "m"  # noqa: E731
    rows = [{"key": key, "unit": unit(key), "material": {"low_minor": 4500, "high_minor": 5500}, "labor": {"low_minor": 4500, "high_minor": 5500},
             "source": "Budget test quote, line row", "as_of": "2026-11-02", "note": None} for key in keys]
    book = {"format": 2, "currency": "USD", "as_of": "2026-11-01", "source": "Budget test quote", "geography": "Chittenden County, VT", "rows": rows,
            "allowances": {"subcontractors": {"excluded": "owner-builder"}, "site_work": None, "permits": None}, "contingency": None, "labor_excluded": None}
    return {"price_book_id": "00000000-0000-4000-8000-0000000000b1", "version": 1, "book": book}


def payload_sizes(doc: dict[str, Any]) -> dict[str, int]:
    snapshot = Snapshot.model_validate(doc)
    schedule = build_schedule(select_schedule(snapshot))
    assemblies = build_assembly_schedule(select_assembly_schedule(snapshot))
    status, estimate, _ = build_estimate(schedule, assemblies, _complete_book(schedule, assemblies), price_table("test"))
    assert status == "CURRENT" and estimate["coverage"] == "complete"
    payloads = {
        "plan2d": build_plan2d(select_plan2d(snapshot)),
        "mesh3d": build_mesh3d(select_mesh3d(snapshot)),
        "timber_schedule": schedule,
        "assembly_schedule": assemblies,
        "preliminary_estimate": estimate,
        "preliminary_estimate (no price book)": build_estimate(schedule, assemblies, None, price_table("test"))[1],
    }
    return {kind: len(canonical_json(payload)) for kind, payload in payloads.items()}


SIZE_CASES = [
    ("Reference House 001 v3", lambda: FIXTURE, REFERENCE_HOUSE_CEILING),
    ("Reference House 001 v3, stud infill", lambda: STUD_INFILL, REFERENCE_HOUSE_CEILING),
    ("largest supported frame", largest_doc, LARGEST_CASE_CEILING),
    ("largest supported frame, stud infill", lambda: with_assembly(largest_doc()), LARGEST_CASE_CEILING),
    ("named largest wall case, stud infill", largest_wall_case, LARGEST_CASE_CEILING),
    ("named largest wall case, straw bale", lambda: largest_wall_case("straw-bale"), LARGEST_CASE_CEILING),
]


@pytest.mark.parametrize(
    "case,doc,ceiling", SIZE_CASES,
    ids=["reference-house", "reference-house-stud-infill", "largest-frame", "largest-frame-stud-infill", "wall-case", "wall-case-straw-bale"],
)
def test_payload_sizes_are_within_budget(case, doc, ceiling, capsys):
    sizes = payload_sizes(doc())
    _print_sizes(capsys, case, sizes, ceiling)
    over = {kind: size for kind, size in sizes.items() if size > ceiling}
    assert not over, f"{case}: payloads over the {ceiling:,}-byte budget (D063, D090): {over}"


def _print_sizes(capsys, case: str, sizes: dict[str, int], ceiling: int) -> None:
    with capsys.disabled():
        print()
        for kind, size in sizes.items():
            print(f"[budget] {case}: {kind} = {size:,} canonical bytes ({size / ceiling:.0%} of {ceiling:,})")


# --- time (§8.2) ------------------------------------------------------------------------------

RUNS = 5
FT = 0.3048


def _median_seconds(run: Callable[[int], Any]) -> tuple[float, list[float]]:
    times = []
    for i in range(RUNS):
        start = time.perf_counter()
        run(i)
        times.append(time.perf_counter() - start)
    return statistics.median(times), times


def _report(capsys, what: str, ceiling: float, median: float, times: list[float], *, gated: bool = True) -> None:
    with capsys.disabled():
        runs = ", ".join(f"{t * 1000:.0f}" for t in times)
        share = f"{median / ceiling:.0%} of the {ceiling:g} s ceiling" if gated else f"reported, not gated ({median / ceiling:.0%} of {ceiling:g} s)"
        print(f"\n[budget] {what}: median {median * 1000:.0f} ms of {RUNS} ({runs} ms), {share}")
    if gated:
        assert median <= ceiling, f"{what}: median {median:.3f} s is over the {ceiling:g} s budget (TEST-002 §8.2, D063)"


def _width_edit(svc: ProjectService, pid: str) -> dict[str, Any]:
    """One foot narrower: every member, connection, wall, and piece is regenerated, and every artifact changes."""
    footprint = next(e for e in head(svc, pid).entities if e.kind == "Footprint")
    return envelope(svc, pid, "SetFootprintDimensions", {"width_m": footprint.width_m - FT, "depth_m": footprint.depth_m})


def _seeded(svc: ProjectService, source: dict[str, Any]) -> str:
    """A project whose head is ``source`` (a large case), with a complete price book and its five artifacts
    derived, so a preview or commit starts from stored payloads as in use."""
    doc = Snapshot.model_validate(source).model_dump(mode="json")
    doc["project_id"], doc["revision_id"] = str(uuid.uuid4()), str(uuid.uuid4())
    snapshot = Snapshot.model_validate(doc)
    with svc.store.transaction() as tx:
        tx.insert_project(ProjectRow(doc["project_id"], doc["revision_id"], 1, T0, ACTOR))
        tx.insert_revision(RevisionRow(doc["revision_id"], doc["project_id"], None, 1, doc["model_schema_version"], snapshot.model_dump(mode="json"), snapshot_fingerprint(snapshot), T0))
    svc.set_price_book(doc["project_id"], book(**FULL_PRICES), actor_id=ACTOR, now=T0)
    statuses = svc.artifacts.derive_revision(doc["project_id"], doc["revision_id"], now=T0)
    assert set(statuses.values()) == {"CURRENT"}, statuses
    return doc["project_id"]


def test_reference_house_preview_time(capsys):
    svc = ProjectService(MemoryStore(), token_key=KEY)
    pid = create(svc).project_id
    command = _width_edit(svc, pid)
    assert len(svc.preview(pid, command, actor_id=ACTOR, now=at(1)).impacted_artifacts) == 7  # warm-up, not timed (ENV-001: embodied_carbon too)
    median, times = _median_seconds(lambda i: svc.preview(pid, command, actor_id=ACTOR, now=at(2 + i)))
    _report(capsys, "preview, Reference House 001 v3, width edit", 1.0, median, times)


def test_reference_house_set_opening_preview_time(capsys):
    """D090: the routine edit a homeowner makes most, one opening 1" wider, previewed on the reference house."""
    svc = ProjectService(MemoryStore(), token_key=KEY)
    pid = create(svc).project_id
    opening = sorted((e for e in head(svc, pid).entities if e.kind == "Opening"), key=lambda o: o.id)[0]
    args = {"opening_id": opening.id, "width_m": opening.width_m + 0.0254, "height_m": opening.height_m, "sill_height_m": opening.sill_height_m, "offset_m": opening.offset_m}
    command = envelope(svc, pid, "SetOpening", args)
    # Warm-up, not timed. The opening's ID, and so which one sorts first, follows the random project ID: on a Level 1 wall
    # the structural checks are impacted too (ANL-001: they read no Level 0 wall); a wider opening changes a carbon volume (ENV-001).
    assert len(svc.preview(pid, command, actor_id=ACTOR, now=at(1)).impacted_artifacts) in (5, 6)
    median, times = _median_seconds(lambda i: svc.preview(pid, command, actor_id=ACTOR, now=at(2 + i)))
    _report(capsys, "preview, Reference House 001 v3, SetOpening", 1.0, median, times)


# TEST-003 item 13: the width preview and the commit are gated on D063's largest frame and reported on the named
# wall case, whose CI times were over half their ceilings.
LARGE_TIME_CASES = [
    pytest.param("largest supported frame", largest_doc, True, id="largest-frame"),
    pytest.param("named largest wall case", largest_wall_case, False, id="wall-case-reported"),
]


@pytest.mark.parametrize("case,source,gated", LARGE_TIME_CASES)
def test_largest_case_preview_time(case, source, gated, capsys):
    svc = ProjectService(MemoryStore(), token_key=KEY)
    pid = _seeded(svc, source())
    command = _width_edit(svc, pid)
    assert len(svc.preview(pid, command, actor_id=ACTOR, now=at(1)).impacted_artifacts) == 7  # warm-up, not timed (ENV-001: embodied_carbon too)
    median, times = _median_seconds(lambda i: svc.preview(pid, command, actor_id=ACTOR, now=at(2 + i)))
    _report(capsys, f"preview, {case}, width edit", 5.0, median, times, gated=gated)


def test_largest_wall_case_set_wall_assembly_preview_time(capsys):
    """D090: switching the named wall case to straw bale replaces every one of its stud infill pieces."""
    svc = ProjectService(MemoryStore(), token_key=KEY)
    pid = _seeded(svc, largest_wall_case())
    snapshot = head(svc, pid)
    straw_bale = next(e.id for e in snapshot.entities if e.kind == "AssemblyDefinition" and e.label == "straw-bale")
    command = envelope(svc, pid, "SetWallAssembly", {"assembly_definition_id": straw_bale})
    assert len(svc.preview(pid, command, actor_id=ACTOR, now=at(1)).impacted_artifacts) == 6  # warm-up, not timed (ENV-001: embodied_carbon too)
    median, times = _median_seconds(lambda i: svc.preview(pid, command, actor_id=ACTOR, now=at(2 + i)))
    _report(capsys, "preview, named largest wall case, SetWallAssembly to straw bale", 5.0, median, times)


@pytest.mark.parametrize("case,source,gated", LARGE_TIME_CASES)
def test_largest_case_commit_time(case, source, gated, capsys):
    """The commit and the derivation of every artifact for the new revision (dependencies.md §6)."""
    svc = ProjectService(MemoryStore(), token_key=KEY)
    doc = source()
    pids = [_seeded(svc, doc) for _ in range(RUNS)]  # a commit is not repeatable, so one project per run
    previewed = []
    for pid in pids:
        command = _width_edit(svc, pid)
        previewed.append((pid, command, svc.preview(pid, command, actor_id=ACTOR, now=at(1)).preview_token))

    def run(i: int) -> None:
        pid, command, token = previewed[i]
        result = svc.commit(pid, command, token, actor_id=ACTOR, now=at(2))
        assert result.http_status == 201 and set(result.artifact_statuses.values()) == {"CURRENT"}, result

    median, times = _median_seconds(run)
    _report(capsys, f"commit with every artifact derived, {case}, width edit", 5.0, median, times, gated=gated)


# --- proposals (TEST-004 §8; D063 item 15 of vs-03.md, D121, D122, D125) ------------------------------
#
# Sizes are the canonical bytes of the routes' bodies: records and list pages through the API (TestClient), previews as
# `ProjectService.preview(...).body`, candidate views per payload (D063's ceilings are per payload). Times are
# in-process through `ProposalService` and `ProjectService`, memory store, median of 5 after one untimed warm-up, on a
# house seeded with a complete price book and its five artifacts derived (`_seeded`). The 20-step proposal is a test
# script row: each of 20 openings' heads 1 cm lower, which always fits (the largest proposal D092 allows).

PROPOSAL_TIME_CEILING = 10.0  # D121


def _twenty_openings(ctx) -> "EngineReply":
    from homedesign.ai.engine import EngineReply

    steps = [{"type": "SetOpening", "args": {"opening_id": o["opening_id"], "width_m": o["width_m"], "height_m": o["height_m"] - 0.01,
                                             "sill_height_m": o["sill_height_m"], "offset_m": o["offset_m"]}} for o in ctx.summary["openings"][:20]]
    assert len(steps) == 20
    return EngineReply(explanation="Lowers the head of 20 openings by 1 cm.", steps=steps, unsupported=None, no_change_reason=None)


def _twenty_openings_last_out_of_range(ctx) -> "EngineReply":
    """D121's worst create: the 20th step is a 90'-0" width, out of range in every attempt, so the outcome is invalid."""
    reply = _twenty_openings(ctx)
    depth = next(r for r in ctx.project["records"] if r["kind"] == "Footprint")["depth_m"]
    reply.steps[-1] = {"type": "SetFootprintDimensions", "args": {"width_m": 90 * FT, "depth_m": depth}}
    return reply


def _assembly(label: str):
    def reply(ctx):
        from homedesign.ai.engine import EngineReply

        definition = next(r for r in ctx.project["records"] if r["kind"] == "AssemblyDefinition" and r["label"] == label)
        return EngineReply(explanation=f"Switches every wall to {label}.", steps=[{"type": "SetWallAssembly", "args": {"assembly_definition_id": definition["id"]}}],
                           unsupported=None, no_change_reason=None)
    return reply


def _one_foot_narrower(ctx):
    from homedesign.ai.engine import EngineReply

    footprint = next(r for r in ctx.project["records"] if r["kind"] == "Footprint")
    step = {"type": "SetFootprintDimensions", "args": {"width_m": footprint["width_m"] - FT, "depth_m": footprint["depth_m"]}}
    return EngineReply(explanation="One foot narrower.", steps=[step], unsupported=None, no_change_reason=None)


def _budget_script() -> dict[str, tuple[Any, ...]]:
    from homedesign.ai.scripted import SCRIPT

    return dict(SCRIPT) | {
        "twenty": (_twenty_openings,),
        "twenty, the last out of range": (_twenty_openings_last_out_of_range,),
        "straw bale": (_assembly("straw-bale"),),
        "one foot narrower": (_one_foot_narrower,),
    }


class _ProposalHouse:
    """A seeded project (`_seeded`) with the proposal service and the budget script."""

    def __init__(self, source: dict[str, Any]) -> None:
        from homedesign.ai.scripted import ScriptedEngine
        from homedesign.project import StoreProposalSource
        from homedesign.project.proposals import ProposalService

        from api_support import NeverLimits

        self.svc = ProjectService(MemoryStore(), token_key=KEY, proposals=StoreProposalSource())
        self.pid = _seeded(self.svc, source)
        self.proposals = ProposalService(self.svc, engine=ScriptedEngine(_budget_script()), limiter=NeverLimits())

    def ask(self, text: str, minute: int = 1) -> dict[str, Any]:
        status, record = self.proposals.create(self.pid, {"request_key": str(uuid.uuid4()), "request_text": text}, actor_id=ACTOR, clock=lambda: at(minute))
        assert status == 201, record
        return record

    def apply(self, record: dict[str, Any]) -> dict[str, Any]:
        assert record["outcome"] == "proposal", record
        return envelope(self.svc, self.pid, "ApplyProposal", {"proposal_id": record["proposal_id"]})

    def preview(self, command: dict[str, Any], minute: int = 2):
        return self.svc.preview(self.pid, command, actor_id=ACTOR, now=at(minute))

    def views(self, record: dict[str, Any], command: dict[str, Any], minute: int = 3) -> dict[str, Any]:
        return self.proposals.views(self.pid, record["proposal_id"], command["command_id"], actor_id=ACTOR, now=at(minute))


def _print_size(capsys, what: str, size: int, ceiling: int, *, gated: bool = True) -> None:
    with capsys.disabled():
        share = f"{size / ceiling:.0%} of {ceiling:,}" if gated else f"reported, not gated ({size / ceiling:.0%} of {ceiling:,})"
        print(f"\n[budget] {what} = {size:,} canonical bytes ({share})")


def _record_at_d105_bounds(char: str) -> dict[str, Any]:
    """A record at D105's bounds through the create route: a 2,000-character request, a 2,000-character explanation,
    a 1,000-character `unsupported`, 20 steps, and 2 failed attempts whose first step (a 10'-0" width) is refused with
    every opening's fit error. Every character `char`."""
    from homedesign.ai.engine import EngineReply
    from homedesign.ai.scripted import SCRIPTED

    from test_proposal_api import make

    def reply(ctx):
        base = _twenty_openings(ctx)
        return EngineReply(explanation=char * 2000, steps=base.steps, unsupported=char * 1000, no_change_reason=None)

    def failing(ctx):
        first = reply(ctx)
        depth = next(r for r in ctx.project["records"] if r["kind"] == "Footprint")["depth_m"]
        first.steps[0] = {"type": "SetFootprintDimensions", "args": {"width_m": 10 * FT, "depth_m": depth}}
        return first

    text = char * 2000

    class Engine:
        identity = SCRIPTED

        def propose(self, request, *, deadline):
            assert request.request_text == text
            return (failing, failing, reply)[len(request.attempts)](request.context)

    api = make(MemoryStore(), Engine())
    pid = api.create()
    response = api.post(f"/api/v1/projects/{pid}/proposals", {"request_key": str(uuid.uuid4()), "request_text": text})
    assert response.status_code == 201, response.text
    record = response.json()
    assert (record["outcome"], len(record["steps"]), [len(a["details"]) >= 24 for a in record["attempts"]]) == ("proposal", 20, [True, True]), record["attempts"]
    return record


def _candidate_payload_sizes(house: _ProposalHouse, text: str) -> dict[str, int]:
    record = house.ask(text)
    command = house.apply(record)
    house.preview(command)
    views = house.views(record, command)
    return {kind: len(canonical_json(views[kind]["payload"])) for kind in ("plan2d", "mesh3d")}


# The scripted rows that make a proposal on Reference House 001 v3 (ai-proposals.md §4.1).
SCRIPTED_PROPOSALS = [
    "Move the first window 10 cm", "Switch to stud infill and make it 40 feet wide", "Remove every window", "Use 10x10 posts",
    "Make it 90 feet wide, or as wide as allowed", "Add a window and a bathroom", "twenty",
]


def test_proposal_body_sizes_are_within_budget(capsys):
    """TEST-004 §8.4 item 6: records at D105's bounds in the costliest character, `ApplyProposal` previews, and the
    candidate views' payloads, at D063's ceilings (256 KiB on the reference house, 2 MB on the named wall case)."""
    over = []

    def check(what: str, size: int, ceiling: int) -> None:
        _print_size(capsys, what, size, ceiling)
        if size > ceiling:
            over.append(f"{what}: {size:,} > {ceiling:,}")

    # Records: U+0001 is the costliest character D113 allows (escaped as \u0001, 6 bytes); ASCII is printed beside it.
    for label, char in (("ASCII", "a"), ("U+0001", "\u0001")):
        check(f"proposal record at D105's bounds, {label}", len(canonical_json(_record_at_d105_bounds(char))), REFERENCE_HOUSE_CEILING)

    # ApplyProposal previews: every scripted proposal on the reference house; the named wall case's assembly and width.
    house = _ProposalHouse(FIXTURE)
    for text in SCRIPTED_PROPOSALS:
        body = house.preview(house.apply(house.ask(text))).body
        check(f"ApplyProposal preview, Reference House 001 v3, {text!r}", len(canonical_json(body)), REFERENCE_HOUSE_CEILING)
    wall_case = _ProposalHouse(largest_wall_case())
    for text in ("straw bale", "one foot narrower"):
        body = wall_case.preview(wall_case.apply(wall_case.ask(text))).body
        check(f"ApplyProposal preview, named largest wall case, {text!r}", len(canonical_json(body)), LARGEST_CASE_CEILING)

    # Candidate views, per payload: the stud infill candidate on the reference house; the 20-step one on the named wall case.
    for kind, size in _candidate_payload_sizes(house, "Switch to stud infill and make it 40 feet wide").items():
        check(f"candidate {kind}, Reference House 001 v3, stud infill and 40'-0\"", size, REFERENCE_HOUSE_CEILING)
    for kind, size in _candidate_payload_sizes(wall_case, "twenty").items():
        check(f"candidate {kind}, named largest wall case, 20 steps", size, LARGEST_CASE_CEILING)
    assert not over, f"proposal bodies over budget (D063, vs-03.md item 15): {over}"


def _list_page(char: str) -> int:
    """The canonical bytes of the list page at the route's maximum `limit` (100), every summary's request 2,000 `char`s."""
    from test_proposal_api import Replying, make

    api = make(MemoryStore(), Replying())  # no_change at once: no steps run
    pid = api.create()
    for k in range(100):
        text = char * 1996 + f"{k:04d}"
        response = api.post(f"/api/v1/projects/{pid}/proposals", {"request_key": str(uuid.uuid4()), "request_text": text})
        assert response.status_code == 201, response.text
    page = api.get(f"/api/v1/projects/{pid}/proposals?limit=100").json()
    assert len(page["proposals"]) == 100 and all(len(p["request_text"]) == 2000 for p in page["proposals"])
    return len(canonical_json(page))


def test_proposal_list_page_size_is_within_budget(capsys):
    """D122: the true largest list page (100 summaries, each request 2,000 of the costliest character) is gated at
    2 MB; the ASCII page of 100 is printed against 256 KiB, not gated."""
    _print_size(capsys, "proposal list page of 100, ASCII", _list_page("a"), REFERENCE_HOUSE_CEILING, gated=False)
    size = _list_page("\u0001")
    _print_size(capsys, "proposal list page of 100, U+0001", size, LARGEST_CASE_CEILING)
    assert size <= LARGEST_CASE_CEILING, f"the largest proposal list page is {size:,} bytes, over D122's {LARGEST_CASE_CEILING:,}"


@pytest.mark.parametrize("phase", ["create", "preview", "views", "commit", "worst create"])
def test_proposal_times(phase, capsys):
    """D121: the server's part of a 20-step proposal on the reference house, each phase gated at 10 s; the worst create
    (3 attempts of 20 steps, `invalid`) printed, not gated."""
    house = _ProposalHouse(FIXTURE)
    what = f"proposal {phase}, Reference House 001 v3, 20 steps"
    if phase in ("create", "worst create"):
        text = "twenty" if phase == "create" else "twenty, the last out of range"
        expected = ("proposal", 0) if phase == "create" else ("invalid", 3)
        record = house.ask(text)  # warm-up, not timed
        assert (record["outcome"], len(record["attempts"])) == expected, record
        median, times = _median_seconds(lambda i: house.ask(text, 2 + i))
        _report(capsys, what + (", 3 attempts, invalid" if phase == "worst create" else ""), PROPOSAL_TIME_CEILING, median, times, gated=phase == "create")
        return
    if phase in ("preview", "views"):
        record = house.ask("twenty")
        command = house.apply(record)
        assert len(house.preview(command).impacted_artifacts) == 5  # warm-up, not timed: lower heads leave the plan unchanged; the volumes change (ENV-001)
        if phase == "preview":
            median, times = _median_seconds(lambda i: house.preview(command, 3 + i))
        else:
            house.views(record, command)  # warm-up, not timed
            median, times = _median_seconds(lambda i: house.views(record, command, 10 + i))
        _report(capsys, what, PROPOSAL_TIME_CEILING, median, times)
        return
    previewed = []  # a commit is not repeatable, so one project per run
    for _ in range(RUNS):
        other = _ProposalHouse(FIXTURE)
        command = other.apply(other.ask("twenty"))
        previewed.append((other, command, other.preview(command).preview_token))

    def run(i: int) -> None:
        other, command, token = previewed[i]
        result = other.svc.commit(other.pid, command, token, actor_id=ACTOR, now=at(5))
        assert result.http_status == 201 and set(result.artifact_statuses.values()) == {"CURRENT"}, result

    median, times = _median_seconds(run)
    _report(capsys, what + ", with every artifact derived", PROPOSAL_TIME_CEILING, median, times)


LARGE_PROPOSAL_CASES = [
    pytest.param("named largest wall case", largest_wall_case, "twenty", 20, id="wall-case-20-steps"),
    pytest.param("largest supported frame", largest_doc, "Remove every window", 9, id="largest-frame-remove-every-window"),
]


@pytest.mark.parametrize("case,source,text,steps", LARGE_PROPOSAL_CASES)
def test_large_house_proposal_times_are_reported(case, source, text, steps, capsys):
    """D125: printed, never gated, one run each (`reported, not gated`). The ceiling in the line is D121's, for scale."""
    doc = source()
    house = _ProposalHouse(doc)
    seconds, record = _seconds_once(lambda: house.ask(text))
    assert (record["outcome"], len(record["steps"])) == ("proposal", steps), record
    _report_once(capsys, f"proposal create, {case}, {steps} steps", seconds)
    command = house.apply(record)
    seconds, preview = _seconds_once(lambda: house.preview(command))
    _report_once(capsys, f"proposal preview, {case}, {steps} steps", seconds)
    seconds, _ = _seconds_once(lambda: house.views(record, command))
    _report_once(capsys, f"proposal views, {case}, {steps} steps", seconds)
    seconds, result = _seconds_once(lambda: house.svc.commit(house.pid, command, preview.preview_token, actor_id=ACTOR, now=at(5)))
    assert result.http_status == 201 and set(result.artifact_statuses.values()) == {"CURRENT"}, result
    _report_once(capsys, f"proposal commit with every artifact derived, {case}, {steps} steps", seconds)


def _seconds_once(run: Callable[[], Any]) -> tuple[float, Any]:
    start = time.perf_counter()
    value = run()
    return time.perf_counter() - start, value


def _report_once(capsys, what: str, seconds: float) -> None:
    with capsys.disabled():
        print(f"\n[budget] {what}: {seconds * 1000:.0f} ms (one run), reported, not gated ({seconds / PROPOSAL_TIME_CEILING:.0%} of {PROPOSAL_TIME_CEILING:g} s)")
