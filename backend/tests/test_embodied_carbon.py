"""ENV-001 §16: embodied carbon — the carbon tables, volumes on the schedules (D165), lines on the estimate's keys (D166),
the carbon book (D167), factors per part, exact rounding, subtotals, gating, stored carbon never netted, the boundary and
the label, the envelope, the selector, and staleness.

§13's hand calculations are reproduced exactly, in whole kilograms. Test values: they say nothing about a real building's carbon.
"""

from __future__ import annotations

import copy
import json
import math

import jsonschema
import psycopg
import pytest

from conftest import FIXTURE, REPO_ROOT
from homedesign.dependencies.registry import ARTIFACT_TYPES, Outcome
from homedesign.estimating import (
    EstimatingSettings,
    amount_kg,
    build_embodied_carbon,
    carbon_derivation,
    carbon_table,
    carbon_table_from,
    carbon_table_problems,
    select_embodied_carbon,
    validate_carbon_book,
)
from homedesign.estimating.carbon import external_inputs
from homedesign.estimating.tables import read_table_file
from homedesign.model import codes
from homedesign.model.jcs import canonical_json
from homedesign.model.schema import Snapshot
from homedesign.project import CommandRejected, ProjectService
from test_project import ACTOR, KEY, T0, at, create, envelope, head, preview_commit

SCHEMA = json.loads((REPO_ROOT / "docs/architecture/schemas/artifacts.v1.schema.json").read_text())
TEST, REAL = carbon_table("test"), carbon_table("real")
EMPTY_DATA = {"table": "empty-carbon", "version": "1", "test_values": False, "boundary": "A1-A3", "region": "Test region",
              "source": "An empty table fixture (ENV-001 §13.4)", "as_of": "2026-12-10", "materials": [], "connections": []}
EMPTY = carbon_table_from(EMPTY_DATA)
NO_CLAY = carbon_table_from({**read_table_file("test-carbon"), "table": "test-carbon-no-clay",
                             "materials": [m for m in read_table_file("test-carbon")["materials"] if m["material"] != "Clay plaster"]})
KIND = "embodied_carbon"
OTHERS = ("plan2d", "mesh3d", "timber_schedule", "assembly_schedule", "preliminary_estimate", "structural_checks")
STRAW_BOOK = {"format": 1, "as_of": "2026-12-01", "source": "Our bale supplier's EPD",
              "materials": [{"material": "Straw", "unit": "kg", "density_kg_m3": 100, "fossil": {"low_g": 50, "high_g": 50}}]}


class TableSettings:
    """An ``EstimatingSettings`` stand-in naming one carbon table (and the test price table)."""

    def __init__(self, carbon):
        self.carbon = carbon

    def price_table(self):
        from homedesign.estimating import price_table

        return price_table("test")

    def carbon_table(self):
        return self.carbon


def service(store, table=TEST):
    from homedesign.dependencies import default_registry

    return ProjectService(store, token_key=KEY, registry=default_registry(estimating=TableSettings(table)))


def project(store, table=TEST):
    svc = service(store, table)
    return svc, create(svc).project_id


def get(svc, pid, now=T0):
    return svc.artifacts.get_artifact(pid, KIND, now=now)


def stud_infill(svc, pid, now):
    stud = next(e for e in head(svc, pid).entities if e.kind == "AssemblyDefinition" and "stud" in e.label)
    preview_commit(svc, pid, envelope(svc, pid, "SetWallAssembly", {"assembly_definition_id": stud.id}), now=now)


def build(table=TEST, book=None, doc=None):
    from homedesign.assemblies.schedule import build_assembly_schedule, select_assembly_schedule
    from homedesign.timber.schedule import build_schedule, select_schedule

    snapshot = Snapshot.model_validate(doc or FIXTURE)
    upstream = {"timber_schedule": Outcome("CURRENT", build_schedule(select_schedule(snapshot))),
                "assembly_schedule": Outcome("CURRENT", build_assembly_schedule(select_assembly_schedule(snapshot)))}
    selection = select_embodied_carbon(upstream)
    row = None if book is None else {"carbon_book_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", "version": 3, "book": book}
    return build_embodied_carbon(selection["timber_schedule"], selection["assembly_schedule"], row, table)


def lines(payload):
    return {li["key"]: li for li in payload["line_items"]}


def kg(part):
    return (part["low_kg"], part["high_kg"])


# --- 1. hand calculations (§13; AC4-05) ---------------------------------------------------------------------------

CASE_A = {  # key: (volume or count, fossil, stored)
    "assembly.straw-bale.bales": (84.03687902268001, (840, 1681), (10084, 11765)),
    "assembly.straw-bale.clay-plaster": (4.757230227455999, (238, 476), (0, 0)),
    "assembly.straw-bale.lime-plaster": (7.135845341183999, (2141, 3568), (0, 0)),
    "connection.BRIDLE": (4, (0, 4), (0, 0)),
    "connection.HOUSED_DOVETAIL": (60, (0, 60), (0, 0)),
    "connection.PEGGED_MORTISE_TENON": (248, (0, 248), (0, 0)),
    "timber.BEAM.8x12": (7.702182273023995, (770, 1540), (5392, 6162)),
    "timber.FLOOR_JOIST.4x8": (2.2653477273599982, (227, 453), (1586, 1812)),
    "timber.KNEE_BRACE.4x6": (1.3615663287975224, (136, 272), (953, 1089)),
    "timber.POST.8x8": (2.869440454655999, (287, 574), (2009, 2296)),
    "timber.PRINCIPAL_RAFTER.8x10": (1.8877897728, (189, 378), (1321, 1510)),
    "timber.PURLIN.6x8": (1.3592086364160003, (136, 272), (951, 1087)),
    "timber.SILL.8x8": (2.5673940910079995, (257, 513), (1797, 2054)),
    "wallframing.BUCK_HEAD.1.5x18": (0.33980215910399997, (34, 68), (238, 272)),
    "wallframing.BUCK_JAMB.1.5x18": (0.9295889795280005, (93, 186), (651, 744)),
    "wallframing.BUCK_SILL.1.5x18": (0.32387393289599997, (32, 65), (227, 259)),
}


def assert_lines(payload, expected):
    got = lines(payload)
    assert list(got) == list(expected)  # the estimate's order (D166)
    for key, (quantity, fossil, stored) in expected.items():
        li = got[key]
        assert (li["quantity_value"], kg(li["fossil"]), kg(li["stored"])) == (quantity, fossil, stored), key


def subtotals(payload):
    return {s["group"]: (kg(s["fossil"]), kg(s["stored"])) for s in payload["subtotals"]}


def materials(payload):
    return {m["material_name"]: (m["volume_m3"], kg(m["fossil"]), kg(m["stored"])) for m in payload["materials"]}


def test_case_a_straw_bale_no_overrides(store):
    svc, pid = project(store)
    env = get(svc, pid)
    p = env["payload"]
    assert (env["status"], p["coverage"], p["stored"]["coverage"]) == ("CURRENT", "complete", "complete")
    assert [w["code"] for w in env["warnings"]] == ["PRELIMINARY_UNVERIFIED", "TEST_VALUES"]
    assert_lines(p, CASE_A)
    bales = lines(p)["assembly.straw-bale.bales"]["fossil"]
    assert (bales["unit"], bales["density_kg_m3"], bales["mass_kg"], bales["low_g"], bales["high_g"]) == ("kg", 100, 8403.687902268001, 100, 200)
    assert materials(p) == {
        "Clay plaster": (4.757230227455999, (238, 476), (0, 0)),
        "Eastern white pine": (20.012929284061514, (2002, 4002), (14009, 16010)),
        "Lime plaster": (7.135845341183999, (2141, 3568), (0, 0)),
        "Spruce-pine-fir": (1.5932650715280006, (159, 319), (1116, 1275)),
        "Straw": (84.03687902268001, (840, 1681), (10084, 11765)),
    }
    assert subtotals(p) == {"frame": ((2002, 4002), (14009, 16010)), "walls": ((3378, 6044), (11200, 13040)), "connections": ((0, 312), (0, 0))}
    assert (p["totals"], p["stored"]["total"]) == ({"low_kg": 5380, "high_kg": 10358}, {"low_kg": 25209, "high_kg": 29050})
    assert p["missing"] == [] and len(p["line_items"]) == 16 and len(p["materials"]) == 5 and len(p["connections"]) == 3


def test_case_b_your_factor_for_straw(store):
    svc, pid = project(store)
    svc.set_carbon_book(pid, STRAW_BOOK, actor_id=ACTOR, now=at(1))
    p = get(svc, pid, at(1))["payload"]
    bales = lines(p)["assembly.straw-bale.bales"]
    assert (kg(bales["fossil"]), bales["fossil"]["from"], bales["fossil"]["source"], bales["fossil"]["as_of"]) == ((420, 420), "override", "Our bale supplier's EPD", "2026-12-01")
    assert (kg(bales["stored"]), bales["stored"]["from"]) == ((10084, 11765), "table")
    assert subtotals(p)["walls"] == ((2958, 4783), (11200, 13040))
    assert (p["totals"], p["stored"]["total"]) == ({"low_kg": 4960, "high_kg": 9097}, {"low_kg": 25209, "high_kg": 29050})
    assert p["carbon_book"] == {"carbon_book_id": p["carbon_book"]["carbon_book_id"], "carbon_book_version": 1, "as_of": "2026-12-01", "source": "Our bale supplier's EPD"}


def test_stud_infill(store):
    svc, pid = project(store)
    stud_infill(svc, pid, at(2))
    p = get(svc, pid, at(2))["payload"]
    m = materials(p)
    assert m["Dense-pack cellulose"] == (23.34889306018499, (233, 467), (1167, 1401))
    assert m["Gypsum board"] == (2.3786151137279994, (476, 714), (0, 0))
    assert m["Sheathing"] == (2.3786151137279994, (714, 951), (1665, 1903))
    assert m["Wood siding"] == (3.5679226705919995, (535, 892), (2498, 2854))
    assert m["Spruce-pine-fir"] == (2.4634611859710005, (247, 493), (1725, 1970))
    framing = {k: (kg(li["fossil"]), kg(li["stored"])) for k, li in lines(p).items() if k.startswith("wallframing.")}
    assert framing == {"wallframing.CRIPPLE.2x6": ((18, 37), (129, 148)), "wallframing.GIRT.2x6": ((28, 55), (194, 221)),
                       "wallframing.HEADER.2x8": ((14, 28), (97, 110)), "wallframing.JACK.2x6": ((5, 9), (32, 36)),
                       "wallframing.KING.2x6": ((62, 123), (432, 493)), "wallframing.ROUGH_SILL.2x6": ((10, 20), (69, 79)),
                       "wallframing.STUD.2x6": ((110, 221), (772, 883))}
    cellulose = lines(p)["assembly.stud-infill.framing"]["fossil"]
    assert cellulose["mass_kg"] == 50.0 * 23.34889306018499
    assert subtotals(p) == {"frame": ((2002, 4002), (14009, 16010)), "walls": ((2205, 3517), (7055, 8128)), "connections": ((0, 312), (0, 0))}
    assert (p["totals"], p["stored"]["total"]) == ({"low_kg": 4207, "high_kg": 7831}, {"low_kg": 21064, "high_kg": 24138})
    assert len(p["line_items"]) == 21 and len(p["materials"]) == 6


def test_empty_table_no_book(store):
    svc, pid = project(store, EMPTY)
    env = get(svc, pid)
    p = env["payload"]
    assert (env["status"], p["coverage"], p["totals"], p["stored"]) == ("UNAVAILABLE", "none", None, {"coverage": "none", "total": None})
    assert [w["code"] for w in env["warnings"]] == ["PRELIMINARY_UNVERIFIED", "CARBON_INPUTS_MISSING"]
    for li in p["line_items"]:
        for part in (li["fossil"], li["stored"]):
            assert part["status"] == "missing" and set(v for k, v in part.items() if k != "status") == {None}
    assert all(s["fossil"]["status"] == "missing" for s in p["subtotals"])


def test_a_table_without_clay_plaster(store):
    svc, pid = project(store, NO_CLAY)
    env = get(svc, pid)
    p = env["payload"]
    assert (env["status"], p["coverage"], p["totals"], p["stored"]) == ("CURRENT", "partial", None, {"coverage": "partial", "total": None})
    assert p["missing"] == [{"key": "material:Clay plaster", "part": "fossil", "text": "Carbon factor for clay plaster"},
                            {"key": "material:Clay plaster", "part": "stored", "text": "Stored-carbon factor for clay plaster"}]
    s = {g["group"]: g for g in p["subtotals"]}
    assert s["walls"]["fossil"] == {"status": "missing", "low_kg": None, "high_kg": None}
    assert (kg(s["frame"]["fossil"]), kg(s["connections"]["fossil"])) == ((2002, 4002), (0, 312))
    assert "CARBON_INPUTS_MISSING" in [w["code"] for w in env["warnings"]]


def test_a_stated_zero_is_known_not_missing():
    p = build()[1]
    lime = lines(p)["assembly.straw-bale.lime-plaster"]["stored"]
    assert (lime["status"], lime["low_g"], lime["low_kg"], lime["high_kg"]) == ("known", 0, 0, 0)


def test_the_real_table_on_the_reference_house(store):
    """§13.4: the real table's figures and gaps on Reference House 001 v3, as recorded in §20."""
    svc, pid = project(store, REAL)
    env = get(svc, pid)
    p = env["payload"]
    assert (env["status"], p["coverage"], p["stored"]["coverage"]) == ("CURRENT", "partial", "partial")
    assert "TEST_VALUES" not in [w["code"] for w in env["warnings"]]
    assert materials(p)["Eastern white pine"][1:] == ((1857, 1857), (13577, 13577))
    assert materials(p)["Straw"][1:] == ((1087, 1087), (10862, 10862))
    assert {m["key"] for m in p["missing"]} == {"material:Clay plaster", "material:Lime plaster", "connection:BRIDLE", "connection:HOUSED_DOVETAIL",
                                                 "connection:PEGGED_MORTISE_TENON"}


# --- 2. tables (§6) -------------------------------------------------------------------------------------------------


def test_both_tables_load_and_validate():
    for name in ("carbon", "test-carbon"):
        assert carbon_table_problems(read_table_file(name)) == []
    assert (TEST.test_values, TEST.region, TEST.source) == (True, "Test region", "Test values, not real data")
    assert (REAL.test_values, read_table_file("carbon")["boundary"]) == (False, "A1-A3")


def test_the_test_table_is_section_6_3_exactly():
    kg_ = lambda lo, hi: {"low_g": lo, "high_g": hi}  # noqa: E731
    want = {"Eastern white pine": ("m3", None, kg_(100000, 200000), kg_(700000, 800000)), "Spruce-pine-fir": ("m3", None, kg_(100000, 200000), kg_(700000, 800000)),
            "Straw": ("kg", 100, kg_(100, 200), kg_(1200, 1400)), "Lime plaster": ("m3", None, kg_(300000, 500000), kg_(0, 0)),
            "Clay plaster": ("m3", None, kg_(50000, 100000), kg_(0, 0)), "Dense-pack cellulose": ("kg", 50, kg_(200, 400), kg_(1000, 1200)),
            "Gypsum board": ("m3", None, kg_(200000, 300000), kg_(0, 0)), "Sheathing": ("m3", None, kg_(300000, 400000), kg_(700000, 800000)),
            "Wood siding": ("m3", None, kg_(150000, 250000), kg_(700000, 800000))}
    assert {k: (r["unit"], r.get("density_kg_m3"), r["fossil"], r["biogenic"]) for k, r in TEST.materials.items()} == want
    assert {k: (r["unit"], r["fossil"], r["biogenic"]) for k, r in TEST.connections.items()} == {
        "PEGGED_MORTISE_TENON": ("each", kg_(0, 1000), kg_(0, 0)), "BRIDLE": ("each", kg_(0, 1000), kg_(0, 0)), "HOUSED_DOVETAIL": ("each", kg_(0, 1000), kg_(0, 0)),
        "STEEL_KNIFE_PLATE": ("each", kg_(20000, 40000), kg_(0, 0)), "JOIST_HANGER": ("each", kg_(2000, 4000), kg_(0, 0))}


def test_the_test_table_covers_both_assemblies_and_all_five_connection_types():
    from homedesign.model.connections import CONNECTION_TYPES

    names = {e["name"] for e in FIXTURE["entities"] if e["kind"] == "Material"}
    assert names <= set(TEST.materials) and set(CONNECTION_TYPES) == set(TEST.connections)


def test_every_real_row_cites_a_source_a_date_and_a_region():
    for row in (*REAL.materials.values(), *REAL.connections.values()):
        assert row["source"].strip() and row["as_of"] == "2026-12-10" and row["region"].strip() and row["basis"].strip()
    data = read_table_file("carbon")
    for banned in ("ICE", "EC3", "Carbon Leadership Forum", "CLF baseline"):  # D168: no licensed or share-alike dataset
        assert all(banned not in row["source"] for row in data["materials"])


@pytest.mark.parametrize(
    ("mutate", "problem"),
    [
        (lambda d: d.update(boundary="A1-C4"), "boundary must be A1-A3"),
        (lambda d: d["materials"][2].pop("density_kg_m3"), "materials[2]: a kg row needs density_kg_m3"),
        (lambda d: d["materials"][0].update(density_kg_m3=400), "materials[0]: density_kg_m3 is only for a kg row"),
        (lambda d: d["materials"][0].update(unit="each"), "materials[0]: unit must be m3 or kg"),
        (lambda d: d["materials"][0]["fossil"].update(low_g=300000), "materials[0].fossil: low_g is above high_g"),
        (lambda d: d["materials"][0].pop("source"), "materials[0]: no source"),
        (lambda d: d["materials"][0].pop("region"), "materials[0]: no region"),
        (lambda d: d["materials"][0].update(as_of="2026-13-01"), "materials[0]: as_of must be a date"),
        (lambda d: d["materials"].append(copy.deepcopy(d["materials"][0])), "duplicate material 'Eastern white pine'"),
        (lambda d: [d["materials"][0].pop(p) for p in ("fossil", "biogenic")], "materials[0]: gives neither fossil nor biogenic"),
        (lambda d: d["connections"][0].update(unit="m3"), "connections[0]: a connection row needs unit 'each'"),
        (lambda d: d["connections"][0].update(connection_type="NAILS"), "connections[0]: connection_type must be one of"),
        (lambda d: d["connections"].append(copy.deepcopy(d["connections"][0])), "duplicate connection type 'PEGGED_MORTISE_TENON'"),
    ],
)
def test_table_validation_finds_each_problem(mutate, problem):
    data = read_table_file("test-carbon")
    mutate(data)
    assert any(problem in p for p in carbon_table_problems(data)), carbon_table_problems(data)
    with pytest.raises(ValueError):
        carbon_table_from(data)


# --- 3. volumes on the schedules (§5; D165) ----------------------------------------------------------------------


def test_aggregate_volumes_are_the_ordered_sums_of_their_members_and_pieces(store):
    svc, pid = project(store)
    stud_infill(svc, pid, at(2))
    snap = head(svc, pid)
    by_id = {e.id: e for e in snap.entities}
    schedule = svc.artifacts.get_artifact(pid, "timber_schedule", now=at(2))["payload"]
    assemblies = svc.artifacts.get_artifact(pid, "assembly_schedule", now=at(2))["payload"]
    for rows, aggregates, kind_field in ((schedule["members"], schedule["aggregates"], "role"), (assemblies["wall_framing"], assemblies["framing_aggregates"], "piece_kind")):
        for a in aggregates:
            total = 0.0
            for row in rows:  # the schedule's order
                if (row[kind_field], row["nominal_section"]) == (a[kind_field], a["nominal_section"]):
                    s = by_id[row["section_id"]]
                    total += s.actual_width_m * s.actual_depth_m * row["length_m"]
                    assert by_id[row["material_id"]].name == a["material_name"]
            assert a["volume_m3"] == total
    frame = 0.0
    for a in schedule["aggregates"]:
        frame += a["volume_m3"]
    assert frame == 20.012929284061514
    framing = 0.0
    for a in assemblies["framing_aggregates"]:
        framing += a["volume_m3"]
    assert framing == 2.4634611859710005
    assert (svc.artifacts.get_artifact(pid, "timber_schedule", now=at(2))["generator_version"],
            svc.artifacts.get_artifact(pid, "assembly_schedule", now=at(2))["generator_version"]) == ("3", "2")


def test_two_materials_in_one_aggregate_fail_the_schedule():
    from homedesign.assemblies.schedule import build_assembly_schedule, select_assembly_schedule
    from homedesign.timber.schedule import build_schedule, select_schedule

    snapshot = Snapshot.model_validate(FIXTURE)
    timber = select_schedule(snapshot)
    timber["members"][1]["material_name"] = "Red oak"  # the second member of the first aggregate in key order
    with pytest.raises(ValueError, match="two materials"):
        build_schedule(timber)
    walls = select_assembly_schedule(snapshot)
    walls["wall_framing"][1]["material_name"] = "Red oak"
    with pytest.raises(ValueError, match="two materials"):
        build_assembly_schedule(walls)


def test_a_failed_schedule_is_failed_not_guessed(store, monkeypatch):
    import homedesign.timber.schedule as timber

    original = timber.select_schedule

    def two_materials(snapshot):
        selection = original(snapshot)
        selection["members"][1]["material_name"] = "Red oak"
        return selection

    from homedesign.dependencies.registry import Derivation

    monkeypatch.setattr(timber, "SCHEDULE", Derivation("timber_schedule", "schedule-vs01", "3", two_materials, timber._derive))
    svc, pid = project(store)
    env = svc.artifacts.get_artifact(pid, "timber_schedule", now=T0)
    assert (env["status"], env["error"]["code"]) == ("FAILED", "DERIVATION_FAILED")
    assert get(svc, pid)["error"]["code"] == "UPSTREAM_NOT_CURRENT"


# --- 4. precedence (§7.2) ---------------------------------------------------------------------------------------------


def test_override_then_table_then_missing_per_part():
    book = {"format": 1, "as_of": "2026-12-01", "source": "Owner's factors",
            "materials": [{"material": "Eastern white pine", "unit": "m3", "biogenic": {"low_g": 600000, "high_g": 650000}, "source": "Our sawyer's EPD", "as_of": "2026-11-20"},
                          {"material": "Clay plaster", "unit": "kg", "density_kg_m3": 1500, "fossil": {"low_g": 20, "high_g": 40}}],
            "connections": [{"connection_type": "BRIDLE", "unit": "each", "fossil": {"low_g": 500, "high_g": 500}}]}
    beam = lines(build(book=book)[1])["timber.BEAM.8x12"]
    assert (beam["fossil"]["from"], beam["fossil"]["source"], beam["fossil"]["region"]) == ("table", "Test values, not real data", "Test region")
    assert (beam["stored"]["from"], beam["stored"]["low_g"], beam["stored"]["source"], beam["stored"]["as_of"], beam["stored"]["region"]) == (
        "override", 600000, "Our sawyer's EPD", "2026-11-20", None)
    assert kg(beam["stored"]) == (amount_kg(600000, 7.702182273023995), amount_kg(650000, 7.702182273023995))
    clay = lines(build(book=book)[1])["assembly.straw-bale.clay-plaster"]
    assert (clay["fossil"]["unit"], clay["fossil"]["density_kg_m3"], clay["fossil"]["source"], clay["fossil"]["as_of"]) == ("kg", 1500, "Owner's factors", "2026-12-01")
    assert kg(clay["fossil"]) == (amount_kg(20, 4.757230227455999, 1500), amount_kg(40, 4.757230227455999, 1500))
    assert (clay["stored"]["from"], clay["stored"]["unit"]) == ("table", "m3")
    bridle = lines(build(book=book)[1])["connection.BRIDLE"]
    assert (bridle["fossil"]["from"], kg(bridle["fossil"])) == ("override", (2, 2))
    empty = lines(build(EMPTY, book)[1])
    assert empty["timber.BEAM.8x12"]["fossil"]["status"] == "missing" and empty["timber.BEAM.8x12"]["stored"]["from"] == "override"


@pytest.mark.parametrize(("factor", "quantity", "density", "expected"), [
    (100000, 7.702182273023995, None, 770), (200, 84.03687902268001, 100, 1681), (1000, 248, None, 248),
    (1, 0.5, None, 0), (3000, 0.5, None, 2), (5, 0.1, None, 0), (500, 1, None, 0), (1500, 1, None, 2), (2500, 1, None, 2),
])
def test_amounts_are_exact_and_rounded_once_half_even(factor, quantity, density, expected):
    assert amount_kg(factor, quantity, density) == expected


# --- 5. overrides (§8; D167) ------------------------------------------------------------------------------------------


def carbon_book(**fields):
    return {"format": 1, "as_of": "2026-12-01", "source": "Owner's factors", **fields}


STRAW = {"material": "Straw", "unit": "kg", "density_kg_m3": 100}


@pytest.mark.parametrize(
    ("fields", "code", "path"),
    [
        ({"format": 2}, codes.INVALID_ENUM, "format"),
        ({"as_of": "2026-12-41"}, codes.INVALID_TIMESTAMP, "as_of"),
        ({"source": " "}, codes.EMPTY_TEXT, "source"),
        ({"materials": [{**STRAW, "material": ""}]}, codes.EMPTY_TEXT, "materials[0].material"),
        ({"materials": [{**STRAW, "fossil": {"low_g": 1}}]}, codes.MISSING_FIELD, "materials[0].fossil.high_g"),
        ({"materials": [{**STRAW, "stored": {"low_g": 1, "high_g": 2}}]}, codes.UNKNOWN_FIELD, "materials[0].stored"),
        ({"materials": [{**STRAW, "unit": "m2"}]}, codes.INVALID_ENUM, "materials[0].unit"),
        ({"connections": [{"connection_type": "NAILS", "unit": "each"}]}, codes.INVALID_ENUM, "connections[0].connection_type"),
        ({"materials": [STRAW, STRAW]}, codes.DUPLICATE_FACTOR_KEY, "materials[1].material"),
        ({"connections": [{"connection_type": "BRIDLE", "unit": "each"}] * 2}, codes.DUPLICATE_FACTOR_KEY, "connections[1].connection_type"),
        ({"materials": [{"material": "Straw", "unit": "each"}]}, codes.FACTOR_UNIT_MISMATCH, "materials[0].unit"),
        ({"materials": [{"material": "Straw", "unit": "kg"}]}, codes.FACTOR_UNIT_MISMATCH, "materials[0].density_kg_m3"),
        ({"materials": [{"material": "Straw", "unit": "m3", "density_kg_m3": 100}]}, codes.FACTOR_UNIT_MISMATCH, "materials[0].density_kg_m3"),
        ({"connections": [{"connection_type": "BRIDLE", "unit": "m3"}]}, codes.FACTOR_UNIT_MISMATCH, "connections[0].unit"),
        ({"materials": [{**STRAW, "fossil": {"low_g": -1, "high_g": 5}}]}, codes.OUT_OF_RANGE, "materials[0].fossil.low_g"),
        ({"materials": [{**STRAW, "biogenic": {"low_g": 9, "high_g": 5}}]}, codes.OUT_OF_RANGE, "materials[0].biogenic.low_g"),
        ({"materials": [{**STRAW, "density_kg_m3": 0}]}, codes.OUT_OF_RANGE, "materials[0].density_kg_m3"),
        ({"connections": [{"connection_type": "BRIDLE", "unit": "each", "fossil": {"low_g": 3, "high_g": 1}}]}, codes.OUT_OF_RANGE, "connections[0].fossil.low_g"),
    ],
)
def test_invalid_carbon_books_are_rejected_with_code_and_path(store, fields, code, path):
    candidate = carbon_book(**fields)
    _, result = validate_carbon_book(candidate)
    assert (code, path) in {(i.code, i.path) for i in result.issues}, [(i.code, i.path) for i in result.issues]
    svc, pid = project(store)
    with pytest.raises(CommandRejected):
        svc.set_carbon_book(pid, candidate, actor_id=ACTOR, now=T0)
    assert svc.get_carbon_book(pid) is None


def test_the_earliest_failing_stage_only():
    _, result = validate_carbon_book(carbon_book(materials=[STRAW, {**STRAW, "fossil": {"low_g": -1, "high_g": 1}}]))
    assert {i.code for i in result.issues} == {codes.DUPLICATE_FACTOR_KEY}


def test_the_shape_is_accepted_versioned_and_stored_as_given(store):
    svc, pid = project(store)
    first = svc.set_carbon_book(pid, STRAW_BOOK, actor_id=ACTOR, now=at(1))
    second = svc.set_carbon_book(pid, carbon_book(materials=[{**STRAW, "biogenic": {"low_g": 1100, "high_g": 1300}, "source": "Bale EPD", "as_of": "2026-11-20", "note": "n"}],
                                                   connections=[{"connection_type": "BRIDLE", "unit": "each", "fossil": {"low_g": 0, "high_g": 0}}]),
                                 actor_id=ACTOR, now=at(2))
    assert (first["version"], second["version"], second["carbon_book_id"]) == (1, 2, first["carbon_book_id"])
    stored = svc.get_carbon_book(pid)
    assert stored["version"] == 2 and stored["book"]["materials"][0]["note"] == "n" and stored["book"]["connections"][0]["connection_type"] == "BRIDLE"
    assert stored["set_at"] == "2026-11-16T00:00:02Z" or stored["set_at"].endswith("Z")
    assert len(svc.list_revisions(pid)) == 1  # not a command: no revision


def test_unused_rows_are_warned(store):
    svc, pid = project(store)
    svc.set_carbon_book(pid, carbon_book(materials=[{"material": "Red oak", "unit": "m3", "fossil": {"low_g": 1, "high_g": 1}}],
                                         connections=[{"connection_type": "JOIST_HANGER", "unit": "each", "fossil": {"low_g": 1, "high_g": 1}}]), actor_id=ACTOR, now=at(1))
    env = get(svc, pid, at(1))
    assert [w["code"] for w in env["warnings"]] == ["PRELIMINARY_UNVERIFIED", "CARBON_ROWS_UNUSED", "TEST_VALUES"]
    assert env["warnings"][1]["message"] == "Carbon book rows match nothing in the design: connection:JOIST_HANGER, material:Red oak."


def test_carbon_books_are_append_only(pg_url):
    from homedesign.project.postgres import PostgresStore

    store = PostgresStore(pg_url)
    svc, pid = project(store)
    svc.set_carbon_book(pid, STRAW_BOOK, actor_id=ACTOR, now=at(1))
    with psycopg.connect(pg_url) as conn, pytest.raises(psycopg.errors.RestrictViolation):
        conn.execute("UPDATE carbon_books SET version = 9 WHERE project_id = %s", (pid,))
    with psycopg.connect(pg_url) as conn, pytest.raises(psycopg.errors.RestrictViolation):
        conn.execute("DELETE FROM carbon_books WHERE project_id = %s", (pid,))


def test_migration_0008_creates_carbon_books():
    from homedesign.project.migrate import migration_files

    names = [name for name, _ in migration_files()]
    assert names[-1] == "0009_alternatives" and "0008_carbon_books" in names and "CREATE TABLE carbon_books" in dict(migration_files())["0008_carbon_books"]


def test_routes_put_get_and_validation(store):
    from api_support import make_api

    api = make_api(store)
    pid = api.create()
    assert api.get(f"/api/v1/projects/{pid}/carbon-book").json() == {"carbon_book": None}
    created = api.put(f"/api/v1/projects/{pid}/carbon-book", STRAW_BOOK)
    assert created.status_code == 201 and set(created.json()) == {"carbon_book_id", "version", "set_at"}
    stored = api.get(f"/api/v1/projects/{pid}/carbon-book").json()["carbon_book"]
    assert stored["book"] == {**STRAW_BOOK, "materials": [{**STRAW_BOOK["materials"][0], "biogenic": None, "source": None, "as_of": None, "note": None}], "connections": []}
    bad = api.put(f"/api/v1/projects/{pid}/carbon-book", carbon_book(materials=[STRAW, STRAW]))
    assert bad.status_code == 422 and bad.json()["error"]["details"][0]["code"] == "DUPLICATE_FACTOR_KEY"
    assert api.get(f"/api/v1/projects/{pid}/artifacts/{KIND}").json()["payload"]["carbon_book"]["carbon_book_version"] == 1


# --- 6. gating, 7. never subtracted, 8. boundary and label (§9–§11) --------------------------------------------------


def walk(value, key=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from walk(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from walk(v, key)
    else:
        yield key, value


@pytest.mark.parametrize("table", [EMPTY, NO_CLAY, TEST, REAL], ids=["empty", "no-clay", "test", "real"])
def test_stored_carbon_is_never_netted(table):
    for book in (None, STRAW_BOOK):
        p = build(table, book)[1]
        assert not any("net" in key.split("_") for key, _ in walk(p))
        assert set(p["stored"]) == {"coverage", "total"} and (p["totals"] is None or set(p["totals"]) == {"low_kg", "high_kg"})
        fossil = [li["fossil"] for li in p["line_items"] if li["fossil"]["status"] == "known"]
        stored = [li["stored"] for li in p["line_items"] if li["stored"]["status"] == "known"]
        if p["totals"]:
            assert p["totals"]["low_kg"] == sum(x["low_kg"] for x in fossil)
        if p["stored"]["total"]:
            assert p["stored"]["total"]["high_kg"] == sum(x["high_kg"] for x in stored)


def test_stored_carbon_is_gated_separately():
    no_biogenic = carbon_table_from({**read_table_file("test-carbon"), "table": "no-straw-biogenic",
                                     "materials": [{k: v for k, v in m.items() if not (m["material"] == "Straw" and k == "biogenic")}
                                                   for m in read_table_file("test-carbon")["materials"]]})
    status, p, warnings = build(no_biogenic)
    assert (status, p["coverage"], p["totals"]) == ("CURRENT", "complete", {"low_kg": 5380, "high_kg": 10358})
    assert p["stored"] == {"coverage": "partial", "total": None}
    assert p["missing"] == [{"key": "material:Straw", "part": "stored", "text": "Stored-carbon factor for straw"}]


def test_the_missing_list_is_per_material_and_type_in_summary_order():
    p = build(EMPTY)[1]
    keys = [(m["key"], m["part"]) for m in p["missing"]]
    materials_ = sorted({li["material_name"] for li in p["line_items"] if li["kind"] != "connection"}, key=lambda s: s.encode("utf-16-be"))
    types = [li["connection_type"] for li in p["line_items"] if li["kind"] == "connection"]
    assert keys == [(f"material:{m}", part) for m in materials_ for part in ("fossil", "stored")] + [(f"connection:{t}", part) for t in types for part in ("fossil", "stored")]
    assert p["missing"][-1]["text"] == "Stored-carbon factor for pegged mortise and tenon joints"


@pytest.mark.parametrize("table", [EMPTY, TEST, REAL], ids=["empty", "test", "real"])
def test_boundary_label_and_assumptions_in_every_payload(table):
    from homedesign.estimating.estimate import NOT_INCLUDED

    p = build(table)[1]
    assert p["boundary"] == {"stages": "A1-A3", "label": "Materials' manufacture (A1–A3, cradle to gate)",
                             "not_included": ["transport to site (A4)", "construction (A5)", "use and maintenance (B1–B7)", "end of life (C1–C4)",
                                              "benefits beyond the life cycle (D)"]}
    assert p["scope"] == {"label": "Frame and walls only: not the carbon of a whole house", "not_included": list(NOT_INCLUDED)}
    assert p["not_computed"] == ["operational energy", "lifecycle cost", "waste", "durability"]
    codes_ = [a["code"] for a in p["assumptions"]]
    assert codes_[:5] == ["FRAME_AND_WALLS_ONLY", "A1_A3_ONLY", "STORED_CARBON_NOT_SUBTRACTED", "REFERENCE_AXIS_VOLUMES", "LAYER_VOLUMES"]
    assert codes_[5:8] == ["REFERENCE_AXIS_LENGTH", "CONNECTIONS_REPRESENTATIONAL", "UNCLASSED_JOINTS_NOT_COUNTED"]
    assert p["carbon_table"]["region"] == table.region


def test_the_payload_never_praises_itself(store):
    svc, pid = project(store)
    env = get(svc, pid)
    text = json.dumps([env["payload"], env["warnings"]]).lower()
    for word in ("low carbon", "low-carbon", "carbon negative", "net zero", "net-zero", "saving", "reduction"):
        assert word not in text


# --- 9. staleness (§12.5; AC4-06) ------------------------------------------------------------------------------------


def test_a_carbon_book_stales_only_embodied_carbon(store):
    svc, pid = project(store)
    before = {t: svc.artifacts.get_artifact(pid, t, now=T0)["input_fingerprint"] for t in OTHERS}
    first = get(svc, pid)["input_fingerprint"]
    svc.set_carbon_book(pid, STRAW_BOOK, actor_id=ACTOR, now=at(1))
    head_id = svc.get_project(pid)["head_revision_id"]
    assert svc.artifacts.statuses(pid, head_id) == {**dict.fromkeys(OTHERS, "CURRENT"), KIND: "STALE"}
    assert get(svc, pid, at(2))["input_fingerprint"] != first
    assert {t: svc.artifacts.get_artifact(pid, t, now=at(2))["input_fingerprint"] for t in OTHERS} == before
    assert len(svc.list_revisions(pid)) == 1 and len(svc.list_operations(pid)) == 1  # no revision, no operation


def test_a_price_book_stales_only_the_estimate(store):
    svc, pid = project(store)
    carbon = get(svc, pid)["input_fingerprint"]
    svc.set_price_book(pid, {"format": 2, "currency": "USD", "as_of": "2026-12-01", "source": "s", "geography": "g", "rows": []}, actor_id=ACTOR, now=at(1))
    statuses = svc.artifacts.statuses(pid, svc.get_project(pid)["head_revision_id"])
    assert (statuses["preliminary_estimate"], statuses[KIND]) == ("STALE", "CURRENT")
    assert get(svc, pid, at(2))["input_fingerprint"] == carbon


def test_a_new_carbon_table_version_stales_only_embodied_carbon(store):
    svc, pid = project(store)
    first = get(svc, pid)["input_fingerprint"]
    bumped = carbon_table_from({**read_table_file("test-carbon"), "version": "2"})
    statuses = service(store, bumped).artifacts.statuses(pid, svc.get_project(pid)["head_revision_id"])
    assert statuses == {**dict.fromkeys(OTHERS, "CURRENT"), KIND: "STALE"}
    assert get(service(store, bumped), pid, at(1))["input_fingerprint"] != first


def test_the_setting_switch_stales_the_estimate_and_embodied_carbon(store):
    from homedesign.dependencies import default_registry

    svc, pid = project(store)
    for t in (*OTHERS, KIND):
        svc.artifacts.get_artifact(pid, t, now=T0)
    real = ProjectService(store, token_key=KEY, registry=default_registry(estimating=EstimatingSettings("real")))
    statuses = real.artifacts.statuses(pid, svc.get_project(pid)["head_revision_id"])
    assert statuses == {**dict.fromkeys(OTHERS, "CURRENT"), "preliminary_estimate": "STALE", KIND: "STALE"}


def test_external_inputs_are_the_identities_only():
    row = {"carbon_book_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", "version": 4, "book": STRAW_BOOK}
    external = external_inputs(row, TEST)
    assert {k: v for k, v in external.items() if not k.startswith("_")} == {
        "carbon_table": {"table": "test-carbon", "version": "1", "test_values": True},
        "overrides": {"carbon_book_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", "carbon_book_version": 4}}
    assert external_inputs(None, TEST)["overrides"] is None


# --- 10. selector exactness (D061) -------------------------------------------------------------------------------------


def test_the_selection_holds_exactly_what_the_builder_reads():
    from homedesign.assemblies.schedule import build_assembly_schedule, select_assembly_schedule
    from homedesign.timber.schedule import build_schedule, select_schedule

    snapshot = Snapshot.model_validate(FIXTURE)
    selection = select_embodied_carbon({"timber_schedule": Outcome("CURRENT", build_schedule(select_schedule(snapshot))),
                                        "assembly_schedule": Outcome("CURRENT", build_assembly_schedule(select_assembly_schedule(snapshot)))})
    assert set(selection["timber_schedule"]) == {"aggregates", "connection_aggregates", "assumptions"}
    assert set(selection["timber_schedule"]["aggregates"][0]) == {"role", "nominal_section", "material_name", "volume_m3"}
    assert set(selection["timber_schedule"]["connection_aggregates"][0]) == {"connection_type", "count"}
    assert set(selection["assembly_schedule"]["layer_aggregates"][0]) == {"assembly_label", "layer", "function", "material_name", "volume_m3"}
    assert set(selection["assembly_schedule"]["framing_aggregates"][0]) == {"piece_kind", "nominal_section", "material_name", "volume_m3"}
    assert select_embodied_carbon({"timber_schedule": Outcome("FAILED"), "assembly_schedule": None}) == {"timber_schedule": None, "assembly_schedule": None}


def test_moving_an_opening_stales_it_only_if_a_volume_changes(store):
    """§12.3: an opening of unchanged size moved along its wall stales `embodied_carbon` if and only if a selected volume
    changes (summed in a new piece order, a double can move by an ulp)."""
    svc, pid = project(store)
    windows = [e for e in head(svc, pid).entities if e.kind == "Opening" and e.opening_kind == "WINDOW"][:4]
    unchanged = 0
    before = get(svc, pid)
    for k, opening in enumerate(windows, start=1):
        args = {"opening_id": opening.id, "width_m": opening.width_m, "height_m": opening.height_m, "sill_height_m": opening.sill_height_m,
                "offset_m": opening.offset_m + 0.05}
        preview_commit(svc, pid, envelope(svc, pid, "SetOpening", args), now=at(k))
        after = get(svc, pid, at(k))
        volumes = lambda env: [li["quantity_value"] for li in env["payload"]["line_items"]]  # noqa: E731
        assert (after["input_fingerprint"] == before["input_fingerprint"]) == (volumes(after) == volumes(before))
        unchanged += after["input_fingerprint"] == before["input_fingerprint"]
        before = after
    assert unchanged >= 1


# --- 11. envelope, 12. determinism, 14. schema ----------------------------------------------------------------------------


def test_envelope_generator_and_test_values(store):
    svc, pid = project(store)
    env = get(svc, pid)
    assert (env["generator_id"], env["generator_version"], env["suitability"], any(env["claims"].values())) == ("carbon-vs04", "1", "preliminary", False)
    assert env["warnings"][-1] == {"code": "TEST_VALUES", "message": "Test values, not real data: these factors say nothing about a real building's carbon."}
    real, real_pid = project(store, REAL)
    assert [w["code"] for w in get(real, real_pid)["warnings"]] == ["PRELIMINARY_UNVERIFIED", "CARBON_INPUTS_MISSING"]
    d = carbon_derivation(TableSettings(TEST))
    assert (d.artifact_type, d.depends_on, ARTIFACT_TYPES[-1]) == (KIND, ("timber_schedule", "assembly_schedule"), KIND)


def test_identical_inputs_give_identical_bytes():
    assert canonical_json(build(book=STRAW_BOOK)[1]) == canonical_json(build(book=copy.deepcopy(STRAW_BOOK))[1])


@pytest.mark.parametrize("table", [EMPTY, NO_CLAY, TEST, REAL], ids=["empty", "no-clay", "test", "real"])
def test_payloads_validate_against_the_committed_schema(table):
    for result in (build(table), build(table, STRAW_BOOK)):
        jsonschema.Draft202012Validator({**SCHEMA, "$ref": "#/$defs/EmbodiedCarbonPayload"}).validate(result[1])
    jsonschema.Draft202012Validator({**SCHEMA, "$ref": "#/$defs/CarbonBook"}).validate(STRAW_BOOK)


def test_the_setting_selects_the_carbon_table_too():
    assert EstimatingSettings("test").carbon_table() is TEST and EstimatingSettings("real").carbon_table() is REAL
    assert EstimatingSettings.from_env({"HOMEDESIGN_ESTIMATING_TABLES": "test"}).carbon_table().table == "test-carbon"
    assert math.isfinite(sum(li["quantity_value"] for li in build()[1]["line_items"]))
