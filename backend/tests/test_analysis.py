"""ANL-001 §17: the structural checks on Reference House 001 v3, with the stand-in site and the test tables.

Hand calculations (§14) are reproduced two ways: against an independent calculation (``analysis_handcalc``) to
1e-9 relative, and against the task file's printed figures at their printed precision. No network.
"""

from __future__ import annotations

import ast
import copy
import dataclasses
import json
import logging
import math
import re
import uuid
from pathlib import Path
from typing import Any

import pytest

from analysis_handcalc import House
from conftest import FIXTURE, fresh_fixture
from homedesign.analysis import (
    AnalysisConfigError,
    AnalysisSettings,
    SiteView,
    StructuralChecksPayload,
    build_structural_checks,
    external_inputs,
    select_structural_checks,
    structural_checks_derivation,
    table_set,
)
from homedesign.analysis.checks import size_class
from homedesign.analysis.loads import COMBINATIONS, Snow
from homedesign.analysis.tables import Table, TableSet
from homedesign.analysis.units import PSF_KPA, PSI_MPA
from homedesign.dependencies.registry import ARTIFACT_TYPES
from homedesign.model.commands import propose
from homedesign.model.jcs import canonical_json
from homedesign.model.schema import Snapshot
from homedesign.site.inputs import SiteInputs
from homedesign.site.providers import (
    ALASKA_LOCAL_VALUES,
    CASE_STUDY,
    LIMIT_AT_SERVICE,
    NO_VALUE,
    NOT_AVAILABLE,
    NOT_CONFIGURED,
    SERVICE_FAILED,
    UNRECOGNIZED_REPLY,
    UNSUPPORTED,
    ElevationResult,
    SnowResult,
)
from homedesign.site.standin import IDENTITY, TEST_SITE, StandinElevationProvider, StandinSnowProvider
from test_ai import imports_of

REL = 1e-9
ANALYSIS_DIR = Path(__file__).resolve().parents[1] / "src" / "homedesign" / "analysis"
RETRIEVED_AT = "2026-12-09T23:30:00.000000Z"
TEST_TABLES = table_set("test")
REAL_TABLES = table_set("real")


def site_at(retrieved_at: str = RETRIEVED_AT) -> SiteInputs:
    snow = dataclasses.replace(StandinSnowProvider().ground_snow_load(TEST_SITE, deadline=0), retrieved_at=retrieved_at)
    return SiteInputs(snow, StandinElevationProvider().elevation(TEST_SITE, deadline=0))


def missing_snow(status: str, reason: str) -> SiteInputs:
    return SiteInputs(SnowResult.missing(status, reason, IDENTITY), ElevationResult.found("150", IDENTITY))


def checks(doc: dict[str, Any] | Snapshot = FIXTURE, site: SiteInputs | None = None, tables: TableSet = TEST_TABLES, *, no_site: bool = False):
    snapshot = doc if isinstance(doc, Snapshot) else Snapshot.model_validate(doc)
    site = None if no_site else (site or site_at())
    ext = external_inputs(site, tables)
    return build_structural_checks(select_structural_checks(snapshot), SiteView(ext["site"], ext["snow_retrieved_on"]), tables)


def with_pitch(rise_per_12: float, doc: dict[str, Any] | None = None) -> Snapshot:
    base = Snapshot.model_validate(doc or FIXTURE)
    roof = next(e for e in base.entities if e.kind == "GableRoof")
    command = {"command_id": str(uuid.uuid4()), "project_id": base.project_id, "base_revision_id": base.revision_id,
               "type": "SetGableRoofParameters", "args": {"pitch_rad": math.atan(rise_per_12 / 12), "eave_overhang_m": roof.eave_overhang_m}}
    return propose(base, command, actor_id="00000000-0000-4000-8000-000000000001", at="2026-12-09T00:00:00Z").change.candidate


@pytest.fixture(scope="module")
def reference() -> tuple[dict[str, Any], tuple]:
    return checks()


@pytest.fixture(scope="module")
def six_twelve() -> tuple[dict[str, Any], tuple]:
    return checks(with_pitch(6))


def member(payload: dict[str, Any], key: str) -> dict[str, Any]:
    return next(m for m in payload["members"] if m["generation_key"] == key)


def calc(payload: dict[str, Any], key: str) -> dict[str, Any]:
    return payload["calculations"][member(payload, key)["calculation"]]


def check(payload: dict[str, Any], key: str, kind: str) -> dict[str, Any]:
    return next(c for c in calc(payload, key)["checks"] if c["check"] == kind)


def load(payload: dict[str, Any], key: str, type_: str, case: str | None = None) -> dict[str, Any]:
    return next(item for item in calc(payload, key)["loads"] if item["type"] == type_ and item.get("snow_case") == case)


def close(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=REL, abs_tol=0.0)


def printed(value: float, figure: str) -> bool:
    """The task file's figure, at its printed precision."""
    decimals = len(figure.split(".")[1]) if "." in figure else 0
    return f"{value:.{decimals}f}" == figure


HOUSE = House(FIXTURE)
HOUSE_612 = House(FIXTURE, 6)
JOIST = "frame/axis-y/x0-x1/j1/y0-y1/plane-L1/joist"
BEAM_Y1 = "frame/axis-x/y1/x0-x1/plane-L1/beam"
BEAM_Y0 = "frame/axis-x/y0/x0-x1/plane-L1/beam"
YBEAM_X0 = "frame/axis-y/x0/y0-y1/plane-L1/beam"
P1, P2 = "frame/roof/x0-x1/south/p1/purlin", "frame/roof/x0-x1/south/p2/purlin"
EAVE = "frame/axis-x/y0/x0-x1/plane-eave/beam"
RAFTER = "frame/roof/x1/south/principal-rafter"
RAFTER_N = "frame/roof/x1/north/principal-rafter"
TIE = "frame/axis-y/x1/y0-y1/plane-eave/beam"
POST1, POST0 = "frame/x1/y0/level-1/post", "frame/x1/y0/level-0/post"
WITHIN, OVER = "within_estimated_loads", "over_capacity"


# --- 1. hand calculations (§14; AC4-02) -----------------------------------------------------------------------


def test_shared_values(reference):
    payload, _ = reference
    snow = payload["basis"]["snow"]
    assert snow["pg_kpa"] == 2.3940129490167923 and snow["Ce"] == snow["Ct"] == 1.2 and snow["Cs"] == 1.0
    assert close(snow["ps_kpa"], 1.008 * 2.3940129490167923) and printed(snow["ps_kpa"], "2.4131651")
    assert snow["pm_kpa"] is None and snow["unbalanced"] is None and snow["cases"] == ["balanced"]
    assert printed(payload["basis"]["live_loads"]["floor_kpa"], "1.9152104") and printed(payload["basis"]["live_loads"]["roof_kpa"], "0.9576052")
    assert PSF_KPA == 0.04788025898033584 and PSI_MPA == 0.006894757293168362
    assert printed(load(payload, BEAM_Y0, "D")["uniform"][0][2] - HOUSE.selfw(HOUSE.member(BEAM_Y0)), "3.9877")  # the wall's line load
    assert printed(HOUSE.wall_line("wall/axis-x/y0/x0-x1/level-1"), "3.9877")
    assert printed(calc(payload, P1)["tributary_width_m"], "1.2192") and printed(calc(payload, P2)["tributary_width_m"], "1.8288")
    assert printed(calc(payload, EAVE)["tributary_width_m"], "1.2192")


def test_joist(reference):
    payload, _ = reference
    _, hand = HOUSE.joist()
    bending = check(payload, JOIST, "bending")
    assert bending["combination"] == "D + L" and bending["CD"] == 1.0
    assert close(bending["ratio"], hand["bending"]["ratio"]) and close(bending["demand"]["M_kNm"], hand["bending"]["M"])
    assert printed(bending["ratio"], "1.3471") and printed(bending["demand"]["M_kNm"], "2.5975")
    assert printed(bending["demand"]["M_kNm"] / (0.1016 * 0.2032 ** 2 / 6) / 1000, "3.7151")
    assert printed(bending["capacity"]["Fb_adj_MPa"], "2.7579")
    assert printed(load(payload, JOIST, "D")["uniform"][0][2], "0.38578") and printed(load(payload, JOIST, "L")["uniform"][0][2], "1.16751")
    live = check(payload, JOIST, "deflection_live")
    assert close(live["ratio"], hand["deflection_live"]["ratio"]) and printed(live["ratio"], "0.6075")
    assert printed(live["demand"]["deflection_m"] * 1000, "6.172") and printed(live["capacity"]["limit_m"] * 1000, "10.160")
    for kind in ("shear", "deflection_total"):
        assert close(check(payload, JOIST, kind)["ratio"], hand[kind]["ratio"])
    assert member(payload, JOIST)["result"] == OVER and member(payload, JOIST)["advice"] == "needs a larger member or a professional's design"


@pytest.mark.parametrize(("key", "hand", "ratio", "moment", "result"), [
    (BEAM_Y1, lambda: HOUSE.l1_x_beam("y1"), "1.0531", "15.9913", OVER),
    (BEAM_Y0, lambda: HOUSE.l1_x_beam("y0"), "0.9791", "14.8672", WITHIN),
    (YBEAM_X0, lambda: HOUSE.l1_y_beam("x0"), "0.5470", "8.3058", WITHIN),
    (P1, lambda: HOUSE.purlin(1), "0.9864", "4.9214", WITHIN),
    (P2, lambda: HOUSE.purlin(2), "1.4592", "7.2805", OVER),
    (EAVE, lambda: HOUSE.eave_beam(), "0.2935", "5.1245", WITHIN),
])
def test_bending_members(reference, key, hand, ratio, moment, result):
    payload, _ = reference
    _, expected = hand()
    for kind in ("bending", "shear", "deflection_live", "deflection_total"):
        assert close(check(payload, key, kind)["ratio"], expected[kind]["ratio"]), kind
    bending = check(payload, key, "bending")
    assert close(bending["demand"]["M_kNm"], expected["bending"]["M"])
    assert printed(bending["ratio"], ratio) and printed(bending["demand"]["M_kNm"], moment)
    assert member(payload, key)["result"] == result and member(payload, key)["governing"]["check"] == "bending"


def test_beam_and_purlin_figures(reference):
    payload, _ = reference
    assert printed(check(payload, BEAM_Y1, "bending")["capacity"]["Fb_adj_MPa"], "4.8263")
    assert printed(check(payload, P2, "bending")["capacity"]["Fb_adj_MPa"], "4.7574") and check(payload, P2, "bending")["CD"] == 1.15
    assert printed(check(payload, EAVE, "bending")["capacity"]["Fb_adj_MPa"], "5.5503")
    assert printed(load(payload, P1, "D")["uniform"][0][2], "0.88348") and printed(load(payload, P1, "S", "balanced")["uniform"][0][2], "2.94213")
    assert printed(load(payload, P2, "D")["uniform"][0][2], "1.26448") and printed(load(payload, P2, "S", "balanced")["uniform"][0][2], "4.41320")
    assert printed(check(payload, P2, "deflection_total")["ratio"], "0.9745")
    assert [p[1] for p in load(payload, BEAM_Y1, "D")["points"]] == pytest.approx([1.4110] * 5, abs=5e-5)
    assert [p[1] for p in load(payload, BEAM_Y1, "L")["points"]] == pytest.approx([4.2703] * 5, abs=5e-5)


def test_rafter(reference):
    payload, _ = reference
    hand = HOUSE.rafter()
    combined = check(payload, RAFTER, "bending_compression")
    expected = hand["south"]["combined"]
    assert combined["combination"] == "D + 0.7S" and combined["snow_case"] == "balanced"
    assert close(combined["ratio"], expected["ratio"]) and close(combined["demand"]["M_kNm"], expected["M"]) and close(combined["demand"]["N_kN"], expected["N"])
    assert close(combined["capacity"]["CP"], expected["CP"]) and close(combined["capacity"]["FcE1_MPa"] * 1000, expected["FcE1"])
    assert close(combined["demand"]["H_kN"], 0.7 * hand["per"]["south"]["S"]["H"] + hand["per"]["south"]["D"]["H"])
    # §14.2 as corrected (implementation notes): the purlins' weight reaches the rafter, and the moment is the span's exact largest.
    assert printed(combined["ratio"], "1.9470") and printed(combined["demand"]["M_kNm"], "17.6939") and printed(combined["demand"]["N_kN"], "32.2132")
    assert printed(combined["capacity"]["CP"], "0.8027") and printed(combined["capacity"]["FcE1_MPa"], "5.7724")
    assert printed(combined["capacity"]["Fc_adj_MPa"], "3.1824") and printed(combined["capacity"]["Fb_adj_MPa"], "4.7574")
    assert printed(calc(payload, RAFTER)["factors"]["le1_m"] / 0.254, "18.0")
    assert printed(hand["per"]["south"]["S"]["H"], "19.1309") and printed(hand["per"]["south"]["D"]["H"], "6.1643")
    assert [p[1] for p in load(payload, RAFTER, "D")["points"]] == pytest.approx([3.2314, 4.6249], abs=5e-5)
    assert [p[1] for p in load(payload, RAFTER, "S", "balanced")["points"]] == pytest.approx([10.7611, 16.1417], abs=5e-5)
    total = check(payload, RAFTER, "deflection_total")
    assert close(total["ratio"], hand["south"]["deflection_total"]["ratio"]) and printed(total["ratio"], "1.1142")
    assert printed(total["demand"]["deflection_m"] * 1000, "28.301") and printed(total["capacity"]["limit_m"] * 1000, "25.400")
    assert close(check(payload, RAFTER, "bending")["ratio"], hand["south"]["bending"]["ratio"])
    assert member(payload, RAFTER)["result"] == OVER and member(payload, RAFTER)["governing"]["check"] == "bending_compression"


def test_tie_and_posts(reference):
    payload, _ = reference
    tie = check(payload, TIE, "tension_bending")
    hand = HOUSE.tie()
    assert close(tie["ratio"], hand["ratio"]) and close(tie["demand"]["T_kN"], hand["T"])
    assert printed(tie["ratio"], "0.1370") and printed(tie["demand"]["T_kN"], "19.5560") and printed(tie["capacity"]["Ft_adj_MPa"], "2.7751")
    assert member(payload, TIE)["result"] == WITHIN
    upper, lower = HOUSE.posts()
    for key, hand_post, ratio, force, cp in ((POST1, upper, "0.2702", "39.9467", "0.90319"), (POST0, lower, "0.4448", "63.6964", "0.87476")):
        post = check(payload, key, "compression")
        assert close(post["ratio"], hand_post["ratio"]) and close(post["demand"]["P_kN"], hand_post["P"]) and close(post["capacity"]["CP"], hand_post["CP"])
        assert printed(post["ratio"], ratio) and printed(post["demand"]["P_kN"], force) and printed(post["capacity"]["CP"], cp)
        assert member(payload, key)["result"] == WITHIN
    assert check(payload, POST1, "compression")["combination"] == "D + 0.7S"
    assert check(payload, POST0, "compression")["combination"] == "D + 0.75L + 0.75(0.7S)"
    assert printed(load(payload, POST1, "D")["axial_kN"], "13.5820") and printed(load(payload, POST1, "S", "balanced")["axial_kN"], "37.6640")
    assert printed(load(payload, POST0, "D")["axial_kN"], "34.3146") and printed(load(payload, POST0, "L")["axial_kN"], "12.8109")


def test_expected_summary(reference):
    payload, warnings = reference
    by_role: dict[tuple[str, str], int] = {}
    for m in payload["members"]:
        by_role[m["role"], m["result"]] = by_role.get((m["role"], m["result"]), 0) + 1
    assert by_role == {("FLOOR_JOIST", OVER): 30, ("BEAM", OVER): 3, ("BEAM", WITHIN): 31, ("PURLIN", WITHIN): 6, ("PURLIN", OVER): 6,
                       ("PRINCIPAL_RAFTER", OVER): 8, ("POST", WITHIN): 24, ("SILL", "not_checked"): 17, ("KNEE_BRACE", "not_checked"): 68}
    over_beams = {m["generation_key"] for m in payload["members"] if m["role"] == "BEAM" and m["result"] == OVER}
    assert over_beams == {f"frame/axis-x/y1/{bay}/plane-L1/beam" for bay in ("x0-x1", "x1-x2", "x2-x3")}
    assert payload["summary"] == {
        "members": 193, "checked": 108, "within_estimated_loads": 61, "over_capacity": 47, "not_checked": 85, "missing_information": 0,
        "connections_not_checked": 312,
        "text": "108 members checked: 61 within estimated loads, 47 over capacity; 85 members and all 312 connections not checked",
    }
    assert [w["code"] for w in warnings] == ["TEST_VALUES"]


def test_unbalanced_snow_at_six_twelve(six_twelve):
    """§14.3: wind from either side (D151); each rafter of the pair is leeward once."""
    payload, _ = six_twelve
    snow = payload["basis"]["snow"]
    assert snow["cases"] == ["balanced", "unbalanced-wind-from-south", "unbalanced-wind-from-north"]
    u = snow["unbalanced"]
    assert close(u["hd_m"], HOUSE_612.hd) and close(u["surcharge_kpa"], HOUSE_612.sur) and close(u["extent_m"], HOUSE_612.ext)
    assert printed(u["gamma_kn_m3"], "3.2203") and printed(u["hd_m"], "0.7105") and printed(u["surcharge_kpa"], "1.6178") and printed(u["extent_m"], "2.6793")
    north_p2 = "frame/roof/x0-x1/north/p2/purlin"
    assert load(payload, north_p2, "S", "unbalanced-wind-from-south")["uniform"][0][2] == pytest.approx(7.37178, abs=5e-6)
    assert load(payload, "frame/roof/x0-x1/north/p1/purlin", "S", "unbalanced-wind-from-south")["uniform"][0][2] == pytest.approx(4.31805, abs=5e-6)
    assert load(payload, north_p2, "S", "unbalanced-wind-from-north")["uniform"][0][2] == pytest.approx(1.32396, abs=5e-6)
    bending = check(payload, north_p2, "bending")
    hand = HOUSE_612.unbalanced_purlin()
    assert close(bending["ratio"], hand["bending"]["ratio"]) and printed(bending["ratio"], "2.1129") and printed(bending["demand"]["M_kNm"], "10.5420")
    assert bending["snow_case"] == "unbalanced-wind-from-south" and member(payload, north_p2)["result"] == OVER
    hand_rafter = HOUSE_612.rafter("wind-from-south")
    north = check(payload, RAFTER_N, "bending_compression")
    assert north["snow_case"] == "unbalanced-wind-from-south" and close(north["ratio"], hand_rafter["north"]["combined"]["ratio"])
    assert printed(north["ratio"], "2.7082") and printed(north["demand"]["M_kNm"], "24.7644") and printed(north["demand"]["N_kN"], "38.7025")
    assert printed(north["capacity"]["CP"], "0.85069")
    south = check(payload, RAFTER, "bending_compression")  # leeward with wind from the north, by symmetry
    assert south["snow_case"] == "unbalanced-wind-from-north" and south["ratio"] == pytest.approx(north["ratio"], rel=1e-12)
    assert hand_rafter["south"]["combined"]["ratio"] < north["ratio"]  # windward with wind from the south: not governing
    assert member(payload, RAFTER)["result"] == member(payload, RAFTER_N)["result"] == OVER


def test_site_states_on_the_reference_house():
    """§14.4 and §10.3, D152: only the members a roof load reaches need the snow load."""
    roof_dependent = {
        *(f"frame/roof/{bay}/{s}/p{i}/purlin" for bay in ("x0-x1", "x1-x2", "x2-x3") for s in ("south", "north") for i in (1, 2)),
        *(f"frame/roof/x{i}/{s}/principal-rafter" for i in range(4) for s in ("south", "north")),
        *(f"frame/axis-x/{y}/{bay}/plane-eave/beam" for y in ("y0", "y2") for bay in ("x0-x1", "x1-x2", "x2-x3")),
        *(f"frame/axis-y/x{i}/{b}/plane-eave/beam" for i in range(4) for b in ("y0-y1", "y1-y2")),
        *(f"frame/x{i}/{y}/level-{lv}/post" for i in range(4) for y in ("y0", "y2") for lv in (0, 1)),
    }
    assert len(roof_dependent) == 50
    cases = [
        (dict(no_site=True), "missing_information", ["No site set: the snow load depends on where the house is"]),
        (dict(site=missing_snow(NOT_AVAILABLE, NO_VALUE)), "missing_information", ["The site's snow load is not available: the lookup gave no usable snow load"]),
        (dict(site=missing_snow(UNSUPPORTED, CASE_STUDY)), "not_checked", "This site needs a site-specific snow study"),
        (dict(site=missing_snow(UNSUPPORTED, ALASKA_LOCAL_VALUES)), "not_checked", "Alaska's local snow values are not supported"),
    ]
    reference, _ = checks()
    for kwargs, result, said in cases:
        payload, _ = checks(**kwargs)
        for m in payload["members"]:
            if m["generation_key"] in roof_dependent:
                assert m["result"] == result, m["generation_key"]
                assert (m["missing"] if result == "missing_information" else m["reason"]) == said
            else:
                ref = member(reference, m["generation_key"])
                assert m["result"] == ref["result"], m["generation_key"]
                if "calculation" in m:
                    assert payload["calculations"][m["calculation"]] == reference["calculations"][ref["calculation"]]
        checked = [m for m in payload["members"] if m["result"] in (WITHIN, OVER)]
        assert len(checked) == 58


def test_real_design_values_make_every_checked_member_missing_information():
    payload, warnings = checks(tables=TableSet(REAL_TABLES.design_values, TEST_TABLES.dead_loads))
    results = {m["role"]: set() for m in payload["members"]}
    for m in payload["members"]:
        results[m["role"]].add(m["result"])
    for m in payload["members"]:
        if m["role"] in ("SILL", "KNEE_BRACE"):
            continue
        assert m["result"] == "missing_information"
        assert any(item.startswith("design values for eastern white pine, ") for item in m["missing"])
    assert payload["summary"]["missing_information"] == 108 and payload["calculations"] == []
    assert "design values for eastern white pine, Dimension" in member(payload, JOIST)["missing"]
    assert "design values for eastern white pine, Beams and Stringers" in member(payload, BEAM_Y1)["missing"]
    assert "design values for eastern white pine, Posts and Timbers" in member(payload, POST0)["missing"]
    assert [w["code"] for w in warnings] == ["TEST_VALUES"]  # the dead-load test table and the stand-in site


# --- 2. loads and combinations (AC4-01) ---------------------------------------------------------------------


def test_combinations_and_load_duration():
    assert [(c.name, c.cd) for c in COMBINATIONS] == [
        ("D", 0.9), ("D + L", 1.0), ("D + Lr", 1.25), ("D + 0.7S", 1.15), ("D + 0.75L + 0.75Lr", 1.25), ("D + 0.75L + 0.75(0.7S)", 1.15)]
    assert dict(COMBINATIONS[5].factors) == {"D": 1.0, "L": 0.75, "S": 0.75 * 0.7}


def test_every_check_names_its_combination_and_cd(reference, six_twelve):
    by_name = {c.name: c.cd for c in COMBINATIONS}
    for payload, _ in (reference, six_twelve):
        for calc_ in payload["calculations"]:
            kinds = {item["type"] for item in calc_["loads"]}
            for c in calc_["checks"]:
                if c["check"].startswith("deflection"):
                    assert "CD" not in c
                    continue
                assert c["CD"] == by_name[c["combination"]]
                assert ("S" in c["combination"]) == ("snow_case" in c)  # one snow case per combination, never two
                used = {"L"} if "L" in c["combination"].replace("Lr", "") else set()
                assert used <= kinds


def test_minimum_snow_only_below_15_degrees_and_unbalanced_only_in_its_range():
    pg, half = 2.3940129490167923, 3.6576
    for rise, minimum, unbalanced in ((3, True, True), (6, False, True), (7, False, True), (7.1, False, False), (9, False, False), (12, False, False)):
        snow = Snow.of(pg, 50.0, math.atan(rise / 12), half)
        assert (snow.pm is not None) == minimum, rise
        assert snow.unbalanced == unbalanced, rise
    low = Snow.of(pg, 50.0, math.atan(3 / 12), half)
    assert low.pm == pytest.approx(30 * PSF_KPA) and low.cases() == ("balanced", "unbalanced-wind-from-south", "unbalanced-wind-from-north", "minimum")
    light = Snow.of(20 * PSF_KPA, 20.0, math.atan(3 / 12), half)
    assert light.pm == 20 * PSF_KPA  # min(pg, 30 psf)
    payload, _ = checks(with_pitch(3))
    assert payload["basis"]["snow"]["cases"] == ["balanced", "unbalanced-wind-from-south", "unbalanced-wind-from-north", "minimum"]
    assert payload["basis"]["snow"]["pm_kpa"] == pytest.approx(30 * PSF_KPA)


def test_size_classes():
    inch = 0.0254
    assert size_class(4 * inch, 8 * inch) == "dimension"
    assert size_class(8 * inch, 12 * inch) == "beams-and-stringers"
    assert {size_class(8 * inch, 8 * inch), size_class(8 * inch, 10 * inch), size_class(6 * inch, 8 * inch)} == {"posts-and-timbers"}
    assert size_class(0.2032, 0.254) == "posts-and-timbers"  # 10.000000000000002 − 8.0 is 2 within the tolerance


# --- 3. members (§5) ---------------------------------------------------------------------------------------


def test_every_member_has_exactly_one_result(reference):
    payload, _ = reference
    keys = [m["generation_key"] for m in payload["members"]]
    members = [e for e in FIXTURE["entities"] if e["kind"] == "TimberMember"]
    assert sorted(keys) == sorted(m["generation_key"] for m in members) and len(keys) == len(set(keys)) == 193
    assert keys == sorted(keys, key=lambda k: k.encode("utf-16-be"))
    for m in payload["members"]:
        assert m["result"] in (WITHIN, OVER, "not_checked", "missing_information")
        assert ("reason" in m) == (m["result"] == "not_checked")
        assert ("missing" in m) == (m["result"] == "missing_information")
        assert ("calculation" in m) == ("governing" in m) == (m["result"] in (WITHIN, OVER)) != ("inputs" in m or m["role"] == "SILL")
        assert ("advice" in m) == (m["result"] == OVER)
        if m["role"] == "SILL":
            assert m["reason"] == "Sills bear on the foundation, which is not modeled"
        if m["role"] == "KNEE_BRACE":
            assert m["reason"] == "Knee braces resist wind and other sideways loads, which are not checked yet"


def test_no_purlins_and_unsupported_layouts():
    doc = fresh_fixture()
    frame = next(e for e in doc["entities"] if e["kind"] == "FrameSystem")
    base = Snapshot.model_validate(doc)
    command = {"command_id": str(uuid.uuid4()), "project_id": base.project_id, "base_revision_id": base.revision_id,
               "type": "SetFrameParameters", "args": {**frame["parameters"], "purlins_per_slope": 0}}
    candidate = propose(base, command, actor_id="00000000-0000-4000-8000-000000000001", at="2026-12-09T00:00:00Z").change.candidate
    payload, _ = checks(candidate)
    reason = "Nothing in the design carries the roof surface between rafters (no purlins)"
    by = {m["generation_key"]: m for m in payload["members"]}
    for key, m in by.items():
        roofed = ("principal-rafter" in key or "plane-eave/beam" in key and ("axis-y" in key or "/y0/" in key or "/y2/" in key)
                  or "/post" in key and ("/y0/" in key or "/y2/" in key))
        if roofed:
            assert m["result"] == "not_checked" and m["reason"] == reason, key
        elif m["role"] in ("FLOOR_JOIST", "POST") or "plane-L1/beam" in key or "/y1/" in key and "plane-eave/beam" in key:
            assert m["result"] in (WITHIN, OVER), key
    assert not [m for m in payload["members"] if m["role"] == "PURLIN"]
    selection = select_structural_checks(Snapshot.model_validate(FIXTURE))
    for change in ({"generation_mode": "MANUAL"}, {"generation_rule_version": "vs99-frame"}):
        altered = copy.deepcopy(selection)
        altered["frame"].update(change)
        payload, _ = build_structural_checks(altered, SiteView(None, None), TEST_TABLES)
        assert {m["result"] for m in payload["members"] if m["role"] != "SILL"} == {"not_checked"}
        assert {m["reason"] for m in payload["members"] if m["role"] != "SILL"} == {"This frame layout is not supported by the checks"}
        assert payload["summary"]["checked"] == 0


def test_members_outside_the_method_or_without_a_species():
    selection = select_structural_checks(Snapshot.model_validate(FIXTURE))
    altered = copy.deepcopy(selection)
    for m in altered["members"]:
        if m["generation_key"] == JOIST:
            m["actual_width_m"], m["actual_depth_m"] = 0.0381, 0.2032  # d/b 5.3 > 4
        if m["generation_key"] == POST0:
            m["species"] = None
            m["density_kg_m3"] = 450.0  # still weighs
    ext = external_inputs(site_at(), TEST_TABLES)
    payload, _ = build_structural_checks(altered, SiteView(ext["site"], ext["snow_retrieved_on"]), TEST_TABLES)
    joist = member(payload, JOIST)
    assert joist == {**{k: joist[k] for k in ("member_id", "generation_key", "role")}, "result": "not_checked",
                     "reason": "Outside the range the method covers", "inputs": {**joist["inputs"], "b_m": 0.0381, "d_m": 0.2032}}
    assert set(joist["inputs"]) == {"length_m", "b_m", "d_m", "tributary_width_m"}
    assert member(payload, POST0)["reason"] == "The material is not a timber species the checks know"


# --- 4. site states (AC4-01, §10.3) --------------------------------------------------------------------------


@pytest.mark.parametrize(("status", "reason", "result", "said"), [
    (NOT_AVAILABLE, NOT_CONFIGURED, "missing_information", "The site's snow load is not available: the snow-load lookup is not set up"),
    (NOT_AVAILABLE, SERVICE_FAILED, "missing_information", "The site's snow load is not available: the lookup failed; set the site again to retry"),
    (NOT_AVAILABLE, LIMIT_AT_SERVICE, "missing_information", "The site's snow load is not available: the lookup failed; set the site again to retry"),
    (NOT_AVAILABLE, NO_VALUE, "missing_information", "The site's snow load is not available: the lookup gave no usable snow load"),
    (NOT_AVAILABLE, UNRECOGNIZED_REPLY, "missing_information", "The site's snow load is not available: the lookup gave no usable snow load"),
    (UNSUPPORTED, CASE_STUDY, "not_checked", "This site needs a site-specific snow study"),
    (UNSUPPORTED, ALASKA_LOCAL_VALUES, "not_checked", "Alaska's local snow values are not supported"),
])
def test_site_states(status, reason, result, said):
    payload, _ = checks(site=missing_snow(status, reason))
    m = member(payload, RAFTER)
    assert m["result"] == result and (m.get("missing") == [said] or m.get("reason") == said)
    assert member(payload, JOIST)["result"] == OVER
    assert payload["basis"]["snow"] is None and payload["basis"]["site"]["snow"]["retrieved_on"] is None


@pytest.mark.parametrize("change", [{"standard": "ASCE/SEI 7-16"}, {"risk_category": 3}])
def test_another_standard_or_risk_category_is_not_checked(change):
    site = site_at()
    site = SiteInputs(dataclasses.replace(site.snow, **change), site.elevation)
    payload, _ = checks(site=site)
    assert member(payload, RAFTER)["result"] == "not_checked"
    assert member(payload, RAFTER)["reason"] == "The site's snow load is not for ASCE/SEI 7-22, Risk Category II, which the checks use"
    assert member(payload, JOIST)["result"] == OVER


def test_the_elevation_is_recorded_never_used():
    site = site_at()
    without = SiteInputs(site.snow, ElevationResult.missing(SERVICE_FAILED, IDENTITY))
    a, _ = checks(site=site)
    b, _ = checks(site=without)
    assert a["members"] == b["members"] and a["calculations"] == b["calculations"]
    assert a["basis"]["site"]["elevation"]["elevation_m"] == 150.0 and b["basis"]["site"]["elevation"]["status"] == "not_available"
    assert a["basis"]["site"]["snow"]["retrieved_on"] == "2026-12-09"


# --- 5. tables (§9) ------------------------------------------------------------------------------------------------


def tables_with(design_rows=None, dead_rows=None) -> TableSet:
    dv, dl = TEST_TABLES.design_values, TEST_TABLES.dead_loads
    return TableSet(Table(dv.table, "t", dv.test_values, dv.source, tuple(design_rows if design_rows is not None else dv.rows)),
                    Table(dl.table, "t", dl.test_values, dl.source, tuple(dead_rows if dead_rows is not None else dl.rows)))


def test_lowest_grade_and_a_set_grade(reference):
    payload, _ = reference
    assert payload["assumptions"][0] == {"code": "LOWEST_GRADE", "message": "Checks assume the lowest structural grade; graded timber may do better."}
    assert calc(payload, JOIST)["grade"] == "No. 3" and calc(payload, JOIST)["grade_assumed"] is True
    rows = [dict(r) for r in TEST_TABLES.design_values.rows]
    rows.append({**rows[0], "grade": "No. 1", "lowest": False, "Fb": {"psi": 800, "cite": "Test value"}})
    selection = select_structural_checks(Snapshot.model_validate(FIXTURE))
    for m in selection["members"]:
        if m["role"] == "FLOOR_JOIST":
            m["grade"] = "No. 1"
        if m["role"] == "BEAM":
            m["grade"] = "Select Structural"
    ext = external_inputs(site_at(), TEST_TABLES)
    graded, _ = build_structural_checks(selection, SiteView(ext["site"], ext["snow_retrieved_on"]), tables_with(design_rows=rows))
    joist = calc(graded, JOIST)
    assert joist["grade"] == "No. 1" and joist["grade_assumed"] is False
    assert close(check(graded, JOIST, "bending")["ratio"], check(payload, JOIST, "bending")["ratio"] / 2)
    assert member(graded, BEAM_Y1)["missing"] == ["design values for this grade (Select Structural) of eastern white pine, Beams and Stringers"]


def test_a_missing_density_or_build_up_names_it():
    dead = [r for r in TEST_TABLES.dead_loads.rows if r.get("material") != {"name": "Straw"} and r.get("buildup") != "roof"]
    payload, _ = checks(tables=tables_with(dead_rows=dead))
    straw, roof = "the weight of straw", "the weight of the roof build-up"
    assert member(payload, BEAM_Y0)["missing"] == [straw] and member(payload, YBEAM_X0)["missing"] == [straw]
    assert member(payload, POST0)["missing"] == [straw, roof]  # the wall above, and the roof
    assert member(payload, POST1)["missing"] == [roof]
    assert member(payload, P1)["missing"] == [roof] and member(payload, RAFTER)["missing"] == [roof]
    assert member(payload, JOIST)["result"] == OVER and member(payload, BEAM_Y1)["result"] == OVER  # no wall, no roof
    assert member(payload, "frame/x1/y1/level-0/post")["result"] == WITHIN  # the middle line carries neither


def test_a_designs_own_density_is_used_and_marked():
    selection = select_structural_checks(Snapshot.model_validate(FIXTURE))
    for wall in selection["walls"]:
        for layer in wall["layers"]:
            if layer["name"] == "Straw":
                layer["density_kg_m3"] = 100.0
    dead = [r for r in TEST_TABLES.dead_loads.rows if r.get("material") != {"name": "Straw"}]
    ext = external_inputs(site_at(), TEST_TABLES)
    payload, _ = build_structural_checks(selection, SiteView(ext["site"], ext["snow_retrieved_on"]), tables_with(dead_rows=dead))
    reference, _ = checks()
    assert check(payload, BEAM_Y0, "bending")["ratio"] == check(reference, BEAM_Y0, "bending")["ratio"]
    straw = [d for d in payload["basis"]["dead_loads"] if d["material"] == "Straw"]
    assert straw == [{"material": "Straw", "kind": "density", "value": 100.0, "unit": "kg/m3", "per": None, "source": "design", "cite": None}]


def test_test_values_warning_exactly_when_a_test_value_is_used():
    real_site = site_at()
    not_test = dataclasses.replace(real_site.snow.source, test_values=False)
    real_site = SiteInputs(dataclasses.replace(real_site.snow, source=not_test), dataclasses.replace(real_site.elevation, source=not_test))
    assert checks(site=real_site, tables=REAL_TABLES)[1] == ()
    assert checks(no_site=True, tables=REAL_TABLES)[1] == ()
    assert [w["code"] for w in checks(site=site_at(), tables=REAL_TABLES)[1]] == ["TEST_VALUES"]
    assert [w["code"] for w in checks(site=real_site, tables=TEST_TABLES)[1]] == ["TEST_VALUES"]
    assert [w["code"] for w in checks(no_site=True, tables=TableSet(REAL_TABLES.design_values, TEST_TABLES.dead_loads))[1]] == ["TEST_VALUES"]


def test_the_real_tables():
    real = REAL_TABLES
    assert real.design_values.rows == () and real.design_values.test_values is False
    assert real.identities() == {"design_values": {"table": "nds-2024-design-values", "version": "1", "test_values": False},
                                 "dead_loads": {"table": "dead-loads", "version": "1", "test_values": False}}
    (row,) = real.dead_loads.rows  # D154: only what a public-domain source gives; never a test value
    assert row["material"] == {"species": "eastern-white-pine"} and row["density"] == {"kg_m3": "392"}
    assert "FPL-GTR-282" in row["cite"] and "Table 5–3a" in row["cite"] and row["read_on"] == "2026-12-09"
    assert real.density("eastern-white-pine", None) == (392.0, row)
    assert real.density("spruce-pine-fir", None) is None and real.buildup("roof") is None and real.buildup("floor") is None
    payload, _ = checks(no_site=True, tables=REAL_TABLES)
    assert member(payload, JOIST)["missing"] == ["design values for eastern white pine, Dimension", "the weight of the floor build-up"]
    assert member(payload, BEAM_Y0)["missing"] == [
        "design values for eastern white pine, Beams and Stringers", "the weight of clay plaster", "the weight of lime plaster",
        "the weight of spruce-pine-fir", "the weight of straw", "the weight of the floor build-up"]
    assert member(payload, RAFTER)["missing"][0] == "No site set: the snow load depends on where the house is"
    test = TEST_TABLES
    assert test.design_values.test_values and test.dead_loads.test_values
    assert test.design_values.source == test.dead_loads.source == "Test values, not real data"


@pytest.mark.parametrize(("env", "tables"), [({}, "real"), ({"HOMEDESIGN_ANALYSIS_TABLES": "test"}, "test"), ({"HOMEDESIGN_ANALYSIS_TABLES": " real "}, "real")])
def test_settings(env, tables):
    assert AnalysisSettings.from_env(env).tables == tables


@pytest.mark.parametrize("value", ["TEST", "fake", "none"])
def test_an_invalid_table_setting_refuses_to_start(value, monkeypatch):
    with pytest.raises(AnalysisConfigError):
        AnalysisSettings.from_env({"HOMEDESIGN_ANALYSIS_TABLES": value})
    from homedesign.api.app import create_app
    from homedesign.api.settings import Settings

    monkeypatch.setenv("HOMEDESIGN_ANALYSIS_TABLES", value)
    with pytest.raises(AnalysisConfigError):
        create_app(Settings(preview_key=bytes(32), store="memory"))


# --- 6. wording (AC4-03) -----------------------------------------------------------------------------------


FORBIDDEN_WORDS = re.compile(r"\b(pass|passes|passed|ok|adequate|safe|compliant|verified|approved)\b", re.IGNORECASE)


def strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for k, v in value.items() for s in (*strings(k), *strings(v))]
    if isinstance(value, list):
        return [s for v in value for s in strings(v)]
    return []


def test_wording(reference, six_twelve):
    from homedesign.dependencies.envelope import STANDING_WARNINGS

    payloads = [reference, six_twelve, checks(no_site=True), checks(site=missing_snow(UNSUPPORTED, CASE_STUDY)), checks(tables=REAL_TABLES)]
    for payload, warnings in payloads:
        texts = strings(payload) + strings(list(warnings)) + strings(list(STANDING_WARNINGS["structural_checks"]))
        assert not [t for t in texts if FORBIDDEN_WORDS.search(t)]
        assert not [t for t in texts if re.search(r"applicable code|meets (the )?code|code[- ]complian(t|ce) (is|was) (met|shown)", t, re.IGNORECASE)]
        assert payload["assurance"] == "automated-preliminary"
    assert STANDING_WARNINGS["structural_checks"][1] == {
        "code": "ANALYSIS_NOT_VERIFIED",
        "message": "Automated estimate on assumed loads and materials. Not reviewed by a licensed engineer, and not a code-compliance check. "
                   "Have a licensed professional review the design before building."}


def test_the_not_checked_list_is_always_present(reference):
    topics = [t["topic"] for t in reference[0]["not_checked"]]
    assert topics == ["wind_seismic", "connections", "foundations", "knee_braces", "snow_drifts", "overhangs", "concentrated_and_partial_loads",
                      "roof_surface"]
    assert checks(no_site=True)[0]["not_checked"] == reference[0]["not_checked"]


# --- 9. privacy (§13) ----------------------------------------------------------------------------------------


ALLOWED_SITE = ("homedesign.site.inputs", "homedesign.site.providers")


def test_import_boundary():
    files = sorted(ANALYSIS_DIR.rglob("*.py"))
    assert {f.name for f in files} >= {"checks.py", "frame.py", "loads.py", "tables.py", "derivation.py", "selection.py", "settings.py"}
    bad = {}
    for f in files:
        for m in imports_of(f):
            if m.startswith(("homedesign.project", "homedesign.api", "homedesign.ai")) or m == "homedesign":
                bad[f.name] = m
            if m.startswith("homedesign.site") and not m.startswith(ALLOWED_SITE):
                bad[f.name] = m
            if m.startswith("homedesign.dependencies") and not m.startswith("homedesign.dependencies.registry"):
                bad[f.name] = m
    assert bad == {}
    names = {node.id for f in files for node in ast.walk(ast.parse(f.read_text())) if isinstance(node, ast.Name)}
    assert "SitePoint" not in names


def test_no_log_line(caplog):
    caplog.set_level(logging.DEBUG)
    checks()
    assert [r for r in caplog.records if r.name.startswith("homedesign.analysis")] == []


# --- 10–12. envelope, determinism, OpenAPI ----------------------------------------------------------------------


def test_determinism():
    a, b = checks(), checks()
    assert canonical_json(a[0]) == canonical_json(b[0]) and a[1] == b[1]


def test_payload_validates_against_the_committed_openapi_document(reference, six_twelve):
    import jsonschema

    from api_support import OPENAPI

    schemas = OPENAPI["components"]["schemas"]
    validator = jsonschema.Draft202012Validator({"$ref": "#/components/schemas/StructuralChecksPayload", "components": {"schemas": schemas}})
    for payload, _ in (reference, six_twelve, checks(no_site=True), checks(tables=REAL_TABLES)):
        validator.validate(payload)
        StructuralChecksPayload.model_validate(payload)
    envelope = schemas["ArtifactEnvelope"]["properties"]["artifact_type"]
    assert "structural_checks" in envelope["enum"] and ARTIFACT_TYPES[-2] == "structural_checks"  # ENV-001 appends embodied_carbon


def test_payload_sizes_stay_within_half_of_d063s_ceilings(reference):
    """TEST-005 gates these; reported here so a regression is seen early (D063: report anything over half)."""
    sizes = {"reference house": len(canonical_json(reference[0]))}
    print(sizes)
    assert sizes["reference house"] <= 262_144 // 2


def test_the_derivation():
    derivation = structural_checks_derivation(AnalysisSettings("test"))
    assert (derivation.artifact_type, derivation.generator_id, derivation.generator_version) == ("structural_checks", "structural-checks-vs04", "1")
    assert derivation.depends_on == ()

    class Tx:
        def __init__(self, lookup):
            self.lookup = lookup

        def get_site_lookup(self, project_id):
            return self.lookup

    none = derivation.external_inputs(Tx(None), "p")
    assert {k: v for k, v in none.items() if not k.startswith("_")} == {
        "site": None, "snow_retrieved_on": None,
        "tables": {"design_values": {"table": "test-design-values", "version": "1", "test_values": True},
                   "dead_loads": {"table": "test-dead-loads", "version": "1", "test_values": True}}}
    site = site_at()
    found = derivation.external_inputs(Tx(site.to_lookup()), "p")
    assert found["site"] == site.fingerprint_fragment()["site"] and found["snow_retrieved_on"] == "2026-12-09"
    assert "retrieved_at" not in json.dumps(found["site"])
    later = derivation.external_inputs(Tx(site_at("2026-12-10T00:00:00.000000Z").to_lookup()), "p")
    assert later["snow_retrieved_on"] == "2026-12-10"
    same_day = derivation.external_inputs(Tx(site_at("2026-12-09T01:00:00.000000Z").to_lookup()), "p")
    assert same_day["snow_retrieved_on"] == "2026-12-09"
    missing = derivation.external_inputs(Tx(missing_snow(NOT_AVAILABLE, SERVICE_FAILED).to_lookup()), "p")
    assert missing["snow_retrieved_on"] is None


# --- 8. staleness and 10. the envelope, through the service (AC4-06; §11.1, §12) -------------------------------


def service(store, tables: str = "test"):
    from homedesign.dependencies.registry import default_registry
    from homedesign.project import ProjectService
    from test_project import KEY
    from test_site import standin_lookup

    return ProjectService(store, token_key=KEY, registry=default_registry(AnalysisSettings(tables)), site=standin_lookup())


def statuses(svc, pid: str) -> dict[str, str]:
    return {e["artifact_type"]: e["status"] for e in svc.artifacts.manifest(pid)["artifacts"]}


def history(svc, pid: str) -> tuple:
    return svc.get_project(pid), svc.list_revisions(pid), [o.operation_id for o in svc.list_operations(pid)]


def fingerprints(svc, pid: str) -> dict[str, str | None]:
    return {e["artifact_type"]: e["input_fingerprint"] for e in svc.artifacts.manifest(pid)["artifacts"]}


def test_staleness_on_site_and_table_changes(store):
    from datetime import timedelta

    from test_project import ACTOR, T0, create, routine_cmd

    svc = service(store)
    created = create(svc)
    pid = created.project_id
    assert created.body()["artifact_statuses"]["structural_checks"] == "CURRENT"
    before, state, initial = fingerprints(svc, pid), history(svc, pid), statuses(svc, pid)
    others = [k for k in ARTIFACT_TYPES if k != "structural_checks"]
    unchanged = {k: initial[k] for k in others}  # the estimate reads no site (EST-002 §12.3)

    def changed(point: dict[str, float] | None, now=T0) -> dict[str, Any]:  # reads before, state, and unchanged as they are now
        if point is None:
            svc.delete_site(pid, actor_id=ACTOR)
        else:
            svc.set_site(pid, point, actor_id=ACTOR, now=now)
        current = statuses(svc, pid)
        assert {k: current[k] for k in others} == unchanged
        assert {k: v for k, v in fingerprints(svc, pid).items() if k in others} == {k: before[k] for k in others}
        assert history(svc, pid) == state  # no revision, no operation, no head change
        return current

    no_site = svc.artifacts.get_artifact(pid, "structural_checks", now=T0)["payload"]
    assert member(no_site, RAFTER)["result"] == "missing_information"
    assert changed({"latitude": 44.2622, "longitude": -72.5809})["structural_checks"] == "STALE"  # set
    found = svc.artifacts.get_artifact(pid, "structural_checks", now=T0)
    assert found["status"] == "CURRENT" and member(found["payload"], RAFTER)["result"] == OVER
    assert found["payload"]["basis"]["site"]["snow"]["reported"] == {"value": "50", "unit": "psf"}
    assert changed({"latitude": 44.5438, "longitude": -72.8143})["structural_checks"] == "STALE"  # replaced: a case study
    case_study = svc.artifacts.get_artifact(pid, "structural_checks", now=T0)["payload"]
    assert member(case_study, RAFTER)["reason"] == "This site needs a site-specific snow study"
    assert changed({"latitude": 10.0, "longitude": 10.0})["structural_checks"] == "STALE"  # the default row: found, 40 psf
    svc.artifacts.get_artifact(pid, "structural_checks", now=T0)
    assert changed({"latitude": 11.0, "longitude": 11.0})["structural_checks"] == "CURRENT"  # same results, same day
    assert changed({"latitude": 12.0, "longitude": 12.0}, T0 + timedelta(days=1))["structural_checks"] == "STALE"  # D153: a new day
    later = svc.artifacts.get_artifact(pid, "structural_checks", now=T0)["payload"]
    assert later["basis"]["site"]["snow"]["retrieved_on"] == "2026-11-20"
    # Deleting returns to the no-site inputs, whose row (derived at creation) this revision still holds: reused, CURRENT.
    assert changed(None)["structural_checks"] == "CURRENT"
    assert member(svc.artifacts.get_artifact(pid, "structural_checks", now=T0)["payload"], RAFTER)["result"] == "missing_information"
    # On a revision committed under a site, deleting it stales the checks.
    svc.set_site(pid, {"latitude": 44.2622, "longitude": -72.5809}, actor_id=ACTOR, now=T0)
    committed = svc.commit(pid, routine_cmd(svc, pid), actor_id=ACTOR, now=T0)
    assert committed.body()["artifact_statuses"]["structural_checks"] == "CURRENT"
    before, state, initial = fingerprints(svc, pid), history(svc, pid), statuses(svc, pid)
    unchanged = {k: initial[k] for k in others}
    assert changed(None)["structural_checks"] == "STALE"
    assert member(svc.artifacts.get_artifact(pid, "structural_checks", now=T0)["payload"], RAFTER)["result"] == "missing_information"
    real = service(store, "real")  # switching HOMEDESIGN_ANALYSIS_TABLES
    current = statuses(real, pid)
    assert current["structural_checks"] == "STALE" and {k: current[k] for k in others} == unchanged
    envelope = real.artifacts.get_artifact(pid, "structural_checks", now=T0)
    assert envelope["payload"]["basis"]["tables"][0]["table"] == "nds-2024-design-values"
    assert history(real, pid) == state


def test_envelope_and_manifest(store):
    from test_project import ACTOR, T0, create, routine_cmd

    svc = service(store)
    created = create(svc)
    pid = created.project_id
    svc.set_site(pid, {"latitude": 44.2622, "longitude": -72.5809}, actor_id=ACTOR, now=T0)
    envelope = svc.artifacts.get_artifact(pid, "structural_checks", now=T0)
    assert envelope["status"] == "CURRENT" and envelope["suitability"] == "preliminary"
    assert envelope["claims"] == {"structurally_verified": False, "construction_approved": False, "permit_ready": False}
    assert (envelope["generator_id"], envelope["generator_version"]) == ("structural-checks-vs04", "1")
    assert [w["code"] for w in envelope["warnings"]] == ["PRELIMINARY_UNVERIFIED", "ANALYSIS_NOT_VERIFIED", "TEST_VALUES"]
    assert [e["artifact_type"] for e in svc.artifacts.manifest(pid)["artifacts"]] == list(ARTIFACT_TYPES)
    committed = svc.commit(pid, routine_cmd(svc, pid), actor_id=ACTOR, now=T0)
    assert list(committed.body()["artifact_statuses"]) == list(ARTIFACT_TYPES)
    assert committed.body()["artifact_statuses"]["structural_checks"] == "CURRENT"
    real = service(store, "real")
    other = create(real)
    bare = real.artifacts.get_artifact(other.project_id, "structural_checks", now=T0)
    assert bare["status"] == "CURRENT" and [w["code"] for w in bare["warnings"]] == ["PRELIMINARY_UNVERIFIED", "ANALYSIS_NOT_VERIFIED"]
    assert bare["payload"]["summary"]["missing_information"] == 108


# --- 7. selector exactness (D061; AC2-04 extended to structural_checks) ---------------------------------------------


def test_what_changes_the_selection():
    from homedesign.model.canonical import fingerprint

    base = Snapshot.model_validate(FIXTURE)
    entities = {e.kind: e for e in base.entities}
    level0 = next(e for e in base.entities if e.kind == "Level" and e.index == 0)
    walls0 = {w.id for w in base.entities if w.kind == "Wall" and w.level_id == level0.id}
    opening0 = next(o for o in base.entities if o.kind == "Opening" and o.wall_id in walls0)
    stud = next(e for e in base.entities if e.kind == "AssemblyDefinition" and e.family == "STUD_INFILL")
    roof = entities["GableRoof"]

    def candidate(type_: str, args: dict[str, Any], on: Snapshot = base) -> Snapshot:
        command = {"command_id": str(uuid.uuid4()), "project_id": on.project_id, "base_revision_id": on.revision_id, "type": type_, "args": args}
        result = propose(on, command, actor_id="00000000-0000-4000-8000-000000000001", at="2026-12-09T00:00:00Z")
        assert result.change is not None, result
        return result.change.candidate

    def selected(snapshot: Snapshot) -> str:
        return fingerprint(select_structural_checks(snapshot))

    with_section = candidate("AddSection", {"nominal_label": "4x10", "actual_width_m": 0.1016, "actual_depth_m": 0.254})
    section_id = next(e.id for e in with_section.entities if e.kind == "Section" and e.nominal_label == "4x10")
    assert selected(with_section) == selected(base)  # an unused section
    changes = {
        "joist section": (candidate("SetMemberSection", {"role": "FLOOR_JOIST", "section_id": section_id}, with_section), True),
        "pitch": (candidate("SetGableRoofParameters", {"pitch_rad": math.atan(8 / 12), "eave_overhang_m": roof.eave_overhang_m}), True),
        "wall assembly": (candidate("SetWallAssembly", {"assembly_definition_id": stud.id}), True),
        "Level 0 opening moved": (candidate("SetOpening", {"opening_id": opening0.id, "width_m": opening0.width_m, "height_m": opening0.height_m,
                                                           "sill_height_m": opening0.sill_height_m, "offset_m": opening0.offset_m + 0.05}), False),
        "connection type": (candidate("SetConnectionType", {"junction_class": "joist-beam", "connection_type": "JOIST_HANGER"}), False),
    }
    for name, (snapshot, changes_selection) in changes.items():
        assert (selected(snapshot) != selected(base)) == changes_selection, name
        if changes_selection:  # and the payload changes with it
            assert canonical_json(checks(snapshot)[0]) != canonical_json(checks(base)[0]), name
