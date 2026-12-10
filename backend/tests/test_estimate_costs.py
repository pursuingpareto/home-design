"""EST-002 §17: cost by category — the price tables, the overrides, materials and labor per line, allowances, contingency,
ranges, gating with no partial sum, the missing list, the scope label, the envelope, and staleness.

§15's hand calculations are reproduced exactly, in cents. Test values: they say nothing about a real building's cost.
"""

from __future__ import annotations

import copy
import json
from fractions import Fraction

import jsonschema
import pytest

from api_support import book
from conftest import REPO_ROOT
from homedesign.estimating import (
    EstimatingConfigError,
    EstimatingSettings,
    amount_minor,
    build_estimate,
    percent_minor,
    price_table,
    table_from,
    table_problems,
    validate_price_book,
)
from homedesign.estimating.tables import read_table_file
from homedesign.model import codes
from homedesign.model.jcs import canonical_json
from homedesign.model.schema import Snapshot
from homedesign.project import CommandRejected, ProjectService
from test_project import ACTOR, KEY, T0, at, create, envelope, head, preview_commit

SCHEMA = json.loads((REPO_ROOT / "docs/architecture/schemas/artifacts.v1.schema.json").read_text())
TEST, REAL = price_table("test"), price_table("real")
EMPTY_DATA = {"table": "empty-prices", "version": "1", "test_values": False, "currency": "USD", "region": "Test region",
              "source": "An empty table fixture (EST-002 §15.3)", "as_of": "2026-12-10", "rows": [], "allowances": [], "contingency": None}
EMPTY = table_from(EMPTY_DATA)
CATEGORIES = ["materials", "labor", "subcontractors", "site_work", "permits", "contingency"]
SCOPE = "Frame and walls only: not the cost of a whole house"
NOT_INCLUDED = ["foundation", "roofing", "floors (decking and finishes)", "windows and doors", "plumbing", "electrical", "heating", "finishes"]
EXCLUDED_SUBS = {"subcontractors": {"excluded": "owner-builder"}}
BEAM = "timber.BEAM.8x12"


class TableSettings:
    def __init__(self, table):
        self.table = table

    def price_table(self):
        return self.table

    def carbon_table(self):  # ENV-001 shares the setting; these tests read the test carbon table
        from homedesign.estimating import carbon_table

        return carbon_table("test")


def service(store, table=TEST):
    from homedesign.dependencies import default_registry

    return ProjectService(store, token_key=KEY, registry=default_registry(estimating=TableSettings(table)))


def project(store, table=TEST):
    svc = service(store, table)
    return svc, create(svc).project_id


def overrides(**fields):
    """A format 2 book with no rows unless given (EST-002 §7.3)."""
    return {"format": 2, "currency": "USD", "as_of": "2026-12-01", "source": "Owner's book", "geography": "Addison County, VT", "rows": [], **fields}


def get(svc, pid, now):
    return svc.artifacts.get_artifact(pid, "preliminary_estimate", now=now)


def cents(dollars: str) -> int:
    return int((Fraction(dollars.replace(",", "").replace("$", "")) * 100))


def r(text: str) -> tuple[int, int]:
    """'$66,206.50–$100,359.57' or '367,615–551,423' (cents) as a (low, high) pair."""
    low, high = text.split("–")
    if "$" in text:
        return cents(low), cents(high)
    return int(low.replace(",", "")), int(high.replace(",", ""))


def categories(payload):
    out = {}
    for c in payload["categories"]:
        out[c["category"]] = (c["low_minor"], c["high_minor"]) if c["status"] == "priced" else c["status"]
    return out


# --- §15.1: Reference House 001 v3, straw bale, the test table -----------------------------------------------

STRAW_LINES = {  # key: (quantity, material, labor) as §15.1 prints them
    "assembly.straw-bale.bales": (183.80769690000002, "367,615–551,423", "551,423–1,102,846"),
    "assembly.straw-bale.clay-plaster": (187.29252863999997, "187,293–374,585", "374,585–749,170"),
    "assembly.straw-bale.lime-plaster": (187.29252863999997, "187,293–374,585", "374,585–749,170"),
    "connection.BRIDLE": (4, "0–0", "120,000–200,000"),
    "connection.HOUSED_DOVETAIL": (60, "0–0", "600,000–1,200,000"),
    "connection.PEGGED_MORTISE_TENON": (248, "0–0", "4,960,000–9,920,000"),
    "timber.BEAM.8x12": (124.35840000000005, "2,487,168–3,730,752", "621,792–1,243,584"),
    "timber.FLOOR_JOIST.4x8": (109.72800000000004, "548,640–877,824", "included"),
    "timber.KNEE_BRACE.4x6": (87.93466793750916, "351,739–527,608", "439,673–879,347"),
    "timber.POST.8x8": (69.49440000000003, "694,944–1,042,416", "347,472–694,944"),
    "timber.PRINCIPAL_RAFTER.8x10": (36.576, "548,640–731,520", "182,880–365,760"),
    "timber.PURLIN.6x8": (43.8912, "351,130–526,694", "219,456–438,912"),
    "timber.SILL.8x8": (62.179200000000016, "621,792–932,688", "310,896–621,792"),
    "wallframing.BUCK_HEAD.1.5x18": (19.507200000000008, "58,522–78,029", "included"),
    "wallframing.BUCK_JAMB.1.5x18": (53.365400000000015, "160,096–213,462", "included"),
    "wallframing.BUCK_SILL.1.5x18": (18.592800000000008, "55,778–74,371", "included"),
}
CASE_A = {"materials": r("$66,206.50–$100,359.57"), "labor": r("$91,027.62–$181,655.25"), "subcontractors": "missing",
          "site_work": r("$5,000–$10,000"), "permits": r("$1,000–$2,000"), "contingency": "missing"}


def assert_lines(payload, expected):
    lines = {li["key"]: li for li in payload["line_items"]}
    assert list(lines) == list(expected)  # key order (UTF-16), as today
    for key, (quantity, material, labor) in expected.items():
        line = lines[key]
        assert line["quantity_value"] == quantity, key
        assert (line["material"]["status"], (line["material"]["low_minor"], line["material"]["high_minor"])) == ("priced", r(material)), key
        if labor == "included":
            assert (line["labor"]["status"], line["labor"]["low_minor"]) == ("included", None), key
        else:
            assert (line["labor"]["status"], (line["labor"]["low_minor"], line["labor"]["high_minor"])) == ("priced", r(labor)), key


def test_case_a_no_overrides(store):
    svc, pid = project(store)
    env = get(svc, pid, T0)
    payload = env["payload"]
    assert_lines(payload, STRAW_LINES)
    assert categories(payload) == CASE_A
    assert (env["status"], payload["coverage"], payload["totals"]) == ("CURRENT", "partial", None)
    assert [w["code"] for w in env["warnings"]] == ["PRELIMINARY_UNVERIFIED", "COST_INPUTS_MISSING", "TEST_VALUES"]
    assert payload["missing"] == [
        {"category": "subcontractors", "key": None, "part": None, "text": "Subcontractors: enter an amount or mark it excluded"},
        {"category": "contingency", "key": None, "part": None, "text": "Contingency: needs every other category priced or excluded"},
    ]
    contingency = payload["categories"][5]  # the rate is known, but a partial subtotal takes none (§9)
    assert (contingency["low_bp"], contingency["high_bp"], contingency["low_minor"], contingency["from"]) == (1000, 2000, None, "table")
    lines = {li["key"]: li for li in payload["line_items"]}
    assert (lines["assembly.straw-bale.bales"]["material"]["low_minor"], lines["assembly.straw-bale.bales"]["material"]["high_minor"]) == (
        round(Fraction(2000) * Fraction(183.80769690000002)), round(Fraction(3000) * Fraction(183.80769690000002)))  # §15.1's example


def test_case_b_subcontractors_excluded(store):
    svc, pid = project(store)
    svc.set_price_book(pid, overrides(allowances=EXCLUDED_SUBS), actor_id=ACTOR, now=at(1))
    env = get(svc, pid, at(1))
    payload = env["payload"]
    assert_lines(payload, STRAW_LINES)
    subtotal = r("$163,234.12–$294,014.82")
    assert categories(payload) == {**CASE_A, "subcontractors": "excluded", "contingency": r("$16,323.41–$58,802.96")}
    assert sum(v[0] for k, v in categories(payload).items() if k != "contingency" and v != "excluded") == subtotal[0]
    assert sum(v[1] for k, v in categories(payload).items() if k != "contingency" and v != "excluded") == subtotal[1]
    assert payload["categories"][2]["reason"] == "owner-builder"
    assert (env["status"], payload["coverage"], payload["missing"]) == ("CURRENT", "complete", [])
    assert payload["totals"] == dict(zip(("low_minor", "high_minor"), r("$179,557.53–$352,817.78")))
    assert [w["code"] for w in env["warnings"]] == ["PRELIMINARY_UNVERIFIED", "TEST_VALUES"]


def test_case_c_your_price_for_beams(store):
    svc, pid = project(store)
    row = {"key": BEAM, "unit": "m", "material": {"low_minor": 25000, "high_minor": 25000}, "labor": {"low_minor": 8000, "high_minor": 8000},
           "source": "Framer's quote #12", "as_of": "2026-11-20", "note": None}
    svc.set_price_book(pid, overrides(allowances=EXCLUDED_SUBS, rows=[row]), actor_id=ACTOR, now=at(1))
    payload = get(svc, pid, at(1))["payload"]
    beam = next(li for li in payload["line_items"] if li["key"] == BEAM)
    assert (beam["material"]["from"], beam["material"]["low_minor"], beam["material"]["high_minor"]) == ("override", 3108960, 3108960)
    assert (beam["labor"]["from"], beam["labor"]["low_minor"], beam["labor"]["high_minor"]) == ("override", 994867, 994867)
    assert (beam["material"]["source"], beam["material"]["as_of"], beam["material"]["region"]) == ("Framer's quote #12", "2026-11-20", "Addison County, VT")
    assert categories(payload) == {**CASE_A, "subcontractors": "excluded", "materials": r("$72,424.42–$94,141.65"),
                                   "labor": r("$94,758.37–$179,168.08"), "contingency": r("$17,318.28–$57,061.95")}
    assert payload["totals"] == dict(zip(("low_minor", "high_minor"), r("$190,501.07–$342,371.68")))


def test_case_d_labor_excluded(store):
    svc, pid = project(store)
    svc.set_price_book(pid, overrides(allowances=EXCLUDED_SUBS, labor_excluded={"reason": "owner-builder: our own labor"}), actor_id=ACTOR, now=at(1))
    payload = get(svc, pid, at(1))["payload"]
    assert categories(payload) == {**CASE_A, "subcontractors": "excluded", "labor": "excluded", "contingency": r("$7,220.65–$22,471.91")}
    assert payload["categories"][1]["reason"] == "owner-builder: our own labor"
    assert payload["totals"] == dict(zip(("low_minor", "high_minor"), r("$79,427.15–$134,831.48")))
    for line in payload["line_items"]:  # D160: included stays included; every other line's labor is excluded, with the reason
        if STRAW_LINES[line["key"]][2] == "included":
            assert line["labor"]["status"] == "included"
        else:
            assert (line["labor"]["status"], line["labor"]["reason"], line["labor"]["low_minor"]) == ("excluded", "owner-builder: our own labor", None)
        assert line["priced"]


def test_labor_excluded_with_a_hired_line_counts_that_line(store):
    """D160: a per-line labor override still wins; the labor category then sums the hired lines, never dropping them."""
    svc, pid = project(store)
    row = {"key": "connection.PEGGED_MORTISE_TENON", "unit": "each", "labor": {"low_minor": 20000, "high_minor": 30000}}
    svc.set_price_book(pid, overrides(allowances=EXCLUDED_SUBS, labor_excluded={"reason": "own labor"}, rows=[row]), actor_id=ACTOR, now=at(1))
    payload = get(svc, pid, at(1))["payload"]
    pmt = next(li for li in payload["line_items"] if li["key"] == "connection.PEGGED_MORTISE_TENON")
    assert (pmt["labor"]["status"], pmt["labor"]["from"], pmt["labor"]["low_minor"], pmt["material"]["from"]) == ("priced", "override", 248 * 20000, "table")
    labor = payload["categories"][1]
    assert (labor["status"], labor["low_minor"], labor["high_minor"], labor["reason"]) == ("priced", 248 * 20000, 248 * 30000, "own labor")
    assert payload["coverage"] == "complete"


# --- §15.2: stud infill, case B --------------------------------------------------------------------------------

STUD_WALL_LINES = {
    "assembly.stud-infill.framing": (167.13595604999995, "167,136–334,272", "167,136–334,272"),
    "assembly.stud-infill.gypsum-board": (187.29252863999997, "187,293–374,585", "187,293–374,585"),
    "assembly.stud-infill.sheathing": (187.29252863999997, "374,585–561,878", "187,293–374,585"),
    "assembly.stud-infill.siding": (187.29252863999997, "561,878–936,463", "374,585–749,170"),
    "wallframing.CRIPPLE.2x6": (34.73450000000002, "17,367–34,735", "included"),
    "wallframing.GIRT.2x6": (51.96840000000002, "25,984–51,968", "included"),
    "wallframing.HEADER.2x8": (19.659600000000008, "9,830–19,660", "included"),
    "wallframing.JACK.2x6": (8.5344, "4,267–8,534", "included"),
    "wallframing.KING.2x6": (115.82400000000005, "57,912–115,824", "included"),
    "wallframing.ROUGH_SILL.2x6": (18.592800000000008, "9,296–18,593", "included"),
    "wallframing.STUD.2x6": (207.2640000000001, "103,632–207,264", "included"),
}


def stud_infill(svc, pid, now):
    stud = next(e for e in head(svc, pid).entities if e.kind == "AssemblyDefinition" and e.label == "stud-infill")
    preview_commit(svc, pid, envelope(svc, pid, "SetWallAssembly", {"assembly_definition_id": stud.id}), now=now)


def test_stud_infill_case_b(store):
    svc, pid = project(store)
    svc.set_price_book(pid, overrides(allowances=EXCLUDED_SUBS, rows=[
        {"key": k, "unit": "m", "material": {"low_minor": 1, "high_minor": 1}} for k in ("wallframing.BUCK_HEAD.1.5x18", "wallframing.BUCK_JAMB.1.5x18", "wallframing.BUCK_SILL.1.5x18")]),
        actor_id=ACTOR, now=at(1))
    stud_infill(svc, pid, at(2))
    env = get(svc, pid, at(2))
    payload = env["payload"]
    frame = {k: v for k, v in STRAW_LINES.items() if k.startswith(("timber.", "connection."))}
    expected = dict(sorted({**frame, **STUD_WALL_LINES}.items(), key=lambda kv: kv[0].encode("utf-16-be")))
    assert len(payload["line_items"]) == 21
    assert_lines(payload, expected)
    assert categories(payload) == {"materials": r("$71,232.33–$110,332.78"), "labor": r("$87,184.76–$173,969.51"), "subcontractors": "excluded",
                                   "site_work": r("$5,000–$10,000"), "permits": r("$1,000–$2,000"), "contingency": r("$16,441.71–$59,260.46")}
    assert payload["totals"] == dict(zip(("low_minor", "high_minor"), r("$180,858.80–$355,562.75")))
    (unused,) = [w for w in env["warnings"] if w["code"] == "PRICE_ROWS_UNUSED"]  # the three buck rows
    assert all(k in unused["message"] for k in ("BUCK_HEAD", "BUCK_JAMB", "BUCK_SILL"))


# --- §15.3: other states ---------------------------------------------------------------------------------------


def test_empty_table_no_book(store):
    svc, pid = project(store, EMPTY)
    env = get(svc, pid, T0)
    payload = env["payload"]
    assert (env["status"], payload["coverage"], payload["totals"]) == ("UNAVAILABLE", "none", None)
    assert all(li["material"]["status"] == li["labor"]["status"] == "missing" for li in payload["line_items"])
    assert categories(payload) == dict.fromkeys(CATEGORIES, "missing")
    assert [w["code"] for w in env["warnings"]] == ["PRELIMINARY_UNVERIFIED", "COST_INPUTS_MISSING"]  # no TEST_VALUES
    # Every line's two parts, then the three allowances, then the contingency, each once, in order (§10.3).
    assert [(m["category"], m["key"], m["part"]) for m in payload["missing"]] == (
        [("materials", li["key"], "material") for li in payload["line_items"]] + [("labor", li["key"], "labor") for li in payload["line_items"]]
        + [("subcontractors", None, None), ("site_work", None, None), ("permits", None, None), ("contingency", None, None)])
    bridle = next(m for m in payload["missing"] if m["key"] == "connection.BRIDLE" and m["part"] == "labor")
    assert bridle["text"] == "Labor price for bridle joints"
    assert payload["missing"][-1]["text"] == "Contingency: enter a percentage range"


def test_the_real_table_reads_labor_as_missing(store):
    """§15.3: D164's rows; every line's labor missing, so partial; materials and contingency from the table where rows exist."""
    svc, pid = project(store, REAL)
    env = get(svc, pid, T0)
    payload = env["payload"]
    assert (env["status"], payload["coverage"], payload["totals"]) == ("CURRENT", "partial", None)
    assert all(li["labor"]["status"] == "missing" for li in payload["line_items"])
    priced = {li["key"]: (li["material"]["low_minor"], li["material"]["high_minor"]) for li in payload["line_items"] if li["material"]["status"] == "priced"}
    assert set(priced) == set(REAL.rows) & {li["key"] for li in payload["line_items"]}
    assert payload["price_table"] == {"table": "prices", "version": REAL.version, "test_values": False, "region": "Vermont", "source": REAL.source, "as_of": REAL.as_of}
    assert "TEST_VALUES" not in [w["code"] for w in env["warnings"]]
    contingency = payload["categories"][5]
    assert (contingency["status"], contingency["low_bp"], contingency["high_bp"]) == ("missing", 1000, 1000)
    lines = {li["key"]: li for li in payload["line_items"]}
    assert lines["timber.POST.8x8"]["material"]["low_minor"] == amount_minor(2887, 69.49440000000003)
    assert lines["timber.POST.8x8"]["material"]["region"] == "New Hampshire (neighboring state)"


def store_legacy(store, pid, book_):
    with store.transaction() as tx:
        tx.insert_price_book({"project_id": pid, "version": 1, "price_book_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "book": book_,
                              "set_by": ACTOR, "set_at": at(1)})


def test_empty_table_with_a_stored_vs01_book(store):
    """§15.3, D162: a VS-01 row is a material price of zero width, "your price"; labor from the table (here none)."""
    svc, pid = project(store, EMPTY)
    legacy = {"currency": "USD", "as_of": "2026-11-01", "source": "VS-01 quote", "geography": "Chittenden County, VT",
              "rows": [{"key": BEAM, "unit": "m", "unit_price_minor": 4725}]}
    store_legacy(store, pid, legacy)
    env = get(svc, pid, at(2))
    payload = env["payload"]
    beam = next(li for li in payload["line_items"] if li["key"] == BEAM)
    assert (beam["material"]["from"], beam["material"]["low_minor"], beam["material"]["high_minor"]) == ("override", 587593, 587593)
    assert (beam["material"]["source"], beam["material"]["as_of"], beam["labor"]["status"]) == ("VS-01 quote", "2026-11-01", "missing")
    assert sum(li["material"]["status"] == "priced" for li in payload["line_items"]) == 1
    assert (env["status"], payload["coverage"], payload["price_book"]["format"]) == ("CURRENT", "partial", 1)
    assert svc.get_price_book(pid)["book"] == legacy  # never rewritten


def test_vs01_book_with_the_test_table_takes_the_tables_labor(store):
    svc, pid = project(store)
    store_legacy(store, pid, {"currency": "USD", "as_of": "2026-11-01", "source": "VS-01 quote", "geography": "VT",
                              "rows": [{"key": BEAM, "unit": "m", "unit_price_minor": 4725}]})
    beam = next(li for li in get(svc, pid, at(2))["payload"]["line_items"] if li["key"] == BEAM)
    assert (beam["material"]["from"], beam["labor"]["from"], beam["labor"]["low_minor"]) == ("override", "table", 621792)


def test_a_section_the_table_lacks_is_missing(store):
    svc, pid = project(store)
    snapshot = head(svc, pid)
    section = next(e for e in snapshot.entities if e.kind == "Section" and e.nominal_label == "8x10")
    preview_commit(svc, pid, envelope(svc, pid, "SetMemberSection", {"role": "BEAM", "section_id": section.id}), now=at(1))
    payload = get(svc, pid, at(1))["payload"]
    line = next(li for li in payload["line_items"] if li["key"] == "timber.BEAM.8x10")
    assert line["material"]["status"] == line["labor"]["status"] == "missing" and not line["priced"]
    assert payload["coverage"] == "partial"
    assert {(m["key"], m["part"]) for m in payload["missing"] if m["key"]} == {("timber.BEAM.8x10", "material"), ("timber.BEAM.8x10", "labor")}


# --- 2. tables ---------------------------------------------------------------------------------------------------


def line_keys(svc, pid, now):
    return {li["key"] for li in get(svc, pid, now)["payload"]["line_items"]}


def test_both_tables_load_and_validate():
    for name in ("prices", "test-prices"):
        assert table_problems(read_table_file(name)) == [], name
    assert TEST.test_values and TEST.source == "Test values, not real data" and TEST.region == "Test region"
    assert not REAL.test_values and REAL.region == "Vermont"


def test_the_test_table_covers_both_assemblies_and_all_five_connection_types(store):
    from homedesign.model.connections import CONNECTION_TYPES

    svc, pid = project(store)
    keys = line_keys(svc, pid, T0)
    stud_infill(svc, pid, at(1))
    keys |= line_keys(svc, pid, at(1))
    keys |= {f"connection.{t}" for t in CONNECTION_TYPES}
    assert keys <= set(TEST.rows) and len(CONNECTION_TYPES) == 5
    assert set(TEST.allowances) == {"site_work", "permits"} and TEST.contingency["low_bp"] == 1000  # no subcontractors row (§6.3)


def test_the_real_table_has_no_labor_and_cites_every_row():
    data = read_table_file("prices")
    assert data["test_values"] is False and data["rows"]
    for row in data["rows"]:
        assert "labor" not in row, row["key"]  # D164: labor waits for the product owner's quotes
        assert row["source"].strip() and row["region"].strip() and row["as_of"] and row["basis"].strip(), row["key"]
        assert "Test value" not in row["source"]
    contingency = data["contingency"]
    assert "GSA" in contingency["source"] and contingency["note"] == "Public-building practice, applied to a preliminary home estimate."


@pytest.mark.parametrize(
    "mutate,problem",
    [
        (lambda t: t["rows"][0].__setitem__("unit", "m2"), "needs unit 'm'"),
        (lambda t: t["rows"][0]["material"].__setitem__("low_minor", 99999), "low_minor is above high_minor"),
        (lambda t: t["rows"][0]["material"].__setitem__("low_minor", -1), "must be integers"),
        (lambda t: t["rows"][0].pop("source"), "no source"),
        (lambda t: t["rows"][0].__setitem__("as_of", "Dec 10"), "as_of must be a date"),
        (lambda t: t["rows"][0].pop("region"), "no region"),
        (lambda t: t["rows"].append(copy.deepcopy(t["rows"][0])), "duplicate key"),
        (lambda t: t["rows"][0].pop("material") and t["rows"][0].pop("labor"), "gives neither"),
        (lambda t: t["allowances"].append(copy.deepcopy(t["allowances"][0])), "duplicate category"),
        (lambda t: t["contingency"].__setitem__("high_bp", 10001), "from 0 to 10000"),
        (lambda t: t.__setitem__("currency", "EUR"), "currency must be USD"),
    ],
)
def test_table_validation_finds_each_problem(mutate, problem):
    data = read_table_file("test-prices")
    mutate(data)
    assert any(problem in p for p in table_problems(data)), table_problems(data)
    with pytest.raises(ValueError):
        table_from(data)


# --- 3. precedence (§7.1) ---------------------------------------------------------------------------------------


def build(table=TEST, book_=None, doc=None):
    from homedesign.assemblies.schedule import build_assembly_schedule, select_assembly_schedule
    from homedesign.timber.schedule import build_schedule, select_schedule
    from conftest import FIXTURE

    snapshot = Snapshot.model_validate(doc or FIXTURE)
    row = None if book_ is None else {"price_book_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "version": 2, "book": book_}
    return build_estimate(build_schedule(select_schedule(snapshot)), build_assembly_schedule(select_assembly_schedule(snapshot)), row, table)


def lines_of(result):
    return {li["key"]: li for li in result[1]["line_items"]}


def test_override_then_table_then_missing_per_part():
    rows = [
        {"key": "timber.POST.8x8", "unit": "m", "labor": {"low_minor": 7000, "high_minor": 7000}},  # labor only: the table's material stays
        {"key": "timber.SILL.8x8", "unit": "m", "material": {"low_minor": 0, "high_minor": 0}, "source": "Our own trees"},  # an entered 0 is a price
        {"key": "timber.PURLIN.6x8", "unit": "m", "labor": "included"},  # "included" from an override
    ]
    lines = lines_of(build(book_=overrides(rows=rows)))
    post, sill, purlin = lines["timber.POST.8x8"], lines["timber.SILL.8x8"], lines["timber.PURLIN.6x8"]
    assert (post["material"]["from"], post["material"]["unit_low_minor"], post["material"]["source"], post["material"]["region"]) == ("table", 10000, "Test values, not real data", "Test region")
    assert (post["labor"]["from"], post["labor"]["unit_low_minor"], post["labor"]["source"], post["labor"]["as_of"]) == ("override", 7000, "Owner's book", "2026-12-01")
    assert (sill["material"]["from"], sill["material"]["low_minor"], sill["material"]["source"], sill["labor"]["from"]) == ("override", 0, "Our own trees", "table")
    assert (purlin["labor"]["status"], purlin["labor"]["from"], purlin["labor"]["low_minor"]) == ("included", "override", None)
    joist = lines["timber.FLOOR_JOIST.4x8"]
    assert (joist["labor"]["status"], joist["labor"]["from"], joist["labor"]["source"]) == ("included", "table", "Test values, not real data")
    empty = lines_of(build(EMPTY, overrides(rows=rows)))
    assert empty["timber.POST.8x8"]["material"]["status"] == "missing" and empty["timber.POST.8x8"]["labor"]["from"] == "override"


# --- 4. overrides (§7.3) ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "fields,code,path",
    [
        ({"format": 1}, codes.INVALID_ENUM, "format"),
        ({"rows": [{"key": BEAM, "unit": "m", "material": {"low_minor": -1, "high_minor": 5}}]}, codes.OUT_OF_RANGE, "rows[0].material.low_minor"),
        ({"rows": [{"key": BEAM, "unit": "m", "labor": {"low_minor": 6, "high_minor": 5}}]}, codes.OUT_OF_RANGE, "rows[0].labor.low_minor"),
        ({"allowances": {"site_work": {"low_minor": 9, "high_minor": 1}}}, codes.OUT_OF_RANGE, "allowances.site_work.low_minor"),
        ({"allowances": {"permits": {"low_minor": -5, "high_minor": 1}}}, codes.OUT_OF_RANGE, "allowances.permits.low_minor"),
        ({"contingency": {"low_bp": 500, "high_bp": 10001}}, codes.OUT_OF_RANGE, "contingency.high_bp"),
        ({"contingency": {"low_bp": 2000, "high_bp": 1000}}, codes.OUT_OF_RANGE, "contingency.low_bp"),
        ({"rows": [{"key": BEAM, "unit": "m"}, {"key": BEAM, "unit": "m"}]}, codes.DUPLICATE_PRICE_KEY, "rows[1].key"),
        ({"rows": [{"key": BEAM, "unit": "each", "material": {"low_minor": 1, "high_minor": 1}}]}, codes.PRICE_UNIT_MISMATCH, "rows[0].unit"),
        ({"allowances": {"subcontractors": {"excluded": " "}}}, codes.EMPTY_TEXT, "allowances.subcontractors.excluded"),
        ({"allowances": {"subcontractors": {"excluded": ""}}}, codes.EMPTY_TEXT, "allowances.subcontractors.excluded"),
        ({"labor_excluded": {"reason": ""}}, codes.EMPTY_TEXT, "labor_excluded.reason"),
        ({"allowances": {"crane": {"low_minor": 1, "high_minor": 1}}}, codes.UNKNOWN_FIELD, "allowances.crane"),
        ({"allowances": {"site_work": {"low_minor": 1}}}, codes.MISSING_FIELD, "allowances.site_work.high_minor"),
        ({"rows": [{"key": BEAM, "unit": "m", "labor": "maybe"}]}, codes.INVALID_ENUM, "rows[0].labor"),
        ({"rows": [{"key": BEAM, "unit": "m", "unit_price_minor": 4725}]}, codes.UNKNOWN_FIELD, "rows[0].unit_price_minor"),
    ],
)
def test_invalid_overrides_are_rejected_with_code_and_path(store, fields, code, path):
    candidate = overrides(**fields)
    _, result = validate_price_book(candidate)
    assert (code, path) in {(i.code, i.path) for i in result.issues}, [(i.code, i.path) for i in result.issues]
    svc, pid = project(store)
    with pytest.raises(CommandRejected):
        svc.set_price_book(pid, candidate, actor_id=ACTOR, now=T0)


def test_the_vs01_shape_is_refused():
    legacy = {"currency": "USD", "as_of": "2026-11-01", "source": "s", "geography": "g", "rows": [{"key": BEAM, "unit": "m", "unit_price_minor": 4725}]}
    _, result = validate_price_book(legacy)
    assert {(i.code, i.path) for i in result.issues} >= {(codes.MISSING_FIELD, "format"), (codes.UNKNOWN_FIELD, "rows[0].unit_price_minor")}


def test_the_full_shape_is_accepted_and_stored_as_given(store):
    full = {"format": 2, "currency": "USD", "as_of": "2026-12-01", "source": "Quotes from our framer", "geography": "Addison County, VT",
            "rows": [{"key": BEAM, "unit": "m", "material": {"low_minor": 25000, "high_minor": 25000}, "labor": {"low_minor": 8000, "high_minor": 8000},
                      "source": "Framer's quote #12", "as_of": "2026-11-20", "note": None}],
            "allowances": {"subcontractors": {"excluded": "owner-builder"}, "site_work": {"low_minor": 400000, "high_minor": 600000, "source": "Crane quote"}, "permits": None},
            "contingency": {"low_bp": 1500, "high_bp": 1500, "source": "Our choice"}, "labor_excluded": None}
    parsed, result = validate_price_book(full)
    assert result is None
    jsonschema.Draft202012Validator({**SCHEMA, "$ref": "#/$defs/PriceBook"}).validate(full)
    svc, pid = project(store)
    svc.set_price_book(pid, full, actor_id=ACTOR, now=at(1))
    assert svc.get_price_book(pid)["book"] == full
    payload = get(svc, pid, at(1))["payload"]
    site, contingency = payload["categories"][3], payload["categories"][5]
    assert (site["status"], site["low_minor"], site["from"], site["source"]) == ("priced", 400000, "override", "Crane quote")
    assert (contingency["low_bp"], contingency["from"], contingency["source"]) == (1500, "override", "Our choice")


# --- 5. allowances and contingency (§8, §9) ---------------------------------------------------------------------


def test_each_allowance_entered_excluded_from_the_table_and_missing():
    result = build(book_=overrides(allowances={"subcontractors": {"low_minor": 300000, "high_minor": 450000}, "site_work": {"excluded": "neighbors help"}}))
    cats = {c["category"]: c for c in result[1]["categories"]}
    assert (cats["subcontractors"]["status"], cats["subcontractors"]["from"], cats["subcontractors"]["source"]) == ("priced", "override", "Owner's book")
    assert (cats["site_work"]["status"], cats["site_work"]["reason"]) == ("excluded", "neighbors help")
    assert (cats["permits"]["status"], cats["permits"]["from"], cats["permits"]["low_minor"]) == ("priced", "table", 100000)
    assert {c["category"]: c["status"] for c in build(EMPTY)[1]["categories"]} == dict.fromkeys(CATEGORIES, "missing")
    assert {name: cats[name]["description"] for name in ("subcontractors", "site_work", "permits")} == {  # D159's words
        "subcontractors": "Trade work on the frame and walls quoted as a lump sum rather than per line (for example a plastering crew's quote), not already in a line's labor.",
        "site_work": "What raising the frame and building the walls needs on site: delivery, crane and raising equipment, staging, and weather protection for the frame and the bales.",
        "permits": "Permit and inspection fees and professional fees for the frame and walls, such as an engineer's review of the frame.",
    }
    assert cats["materials"]["description"] is None


def test_contingency_only_on_a_complete_subtotal():
    partial = build()[1]["categories"][5]
    assert (partial["status"], partial["low_minor"], partial["low_bp"]) == ("missing", None, 1000)
    complete = build(book_=overrides(allowances=EXCLUDED_SUBS))[1]
    subtotal = [sum(c[k] for c in complete["categories"][:5] if c["status"] == "priced") for k in ("low_minor", "high_minor")]
    contingency = complete["categories"][5]
    assert (contingency["low_minor"], contingency["high_minor"]) == (percent_minor(subtotal[0], 1000), percent_minor(subtotal[1], 2000))


@pytest.mark.parametrize(
    "amount,bp,expected",
    [(5, 1000, 0), (15, 1000, 2), (25, 1000, 2), (35, 1000, 4), (1, 5000, 0), (3, 5000, 2), (16323412, 1000, 1632341), (29401482, 2000, 5880296),
     (0, 2000, 0), (12345, 0, 0), (12345, 10000, 12345), (7220650, 1000, 722065)],
)
def test_basis_point_rounding_is_exact_half_even(amount, bp, expected):
    assert percent_minor(amount, bp) == expected == round(Fraction(amount * bp, 10000))


# --- 6. gating (§10) and 7. the scope label (§11) ----------------------------------------------------------------


def test_coverage_statuses_and_totals():
    none, partial, complete = build(EMPTY), build(), build(book_=overrides(allowances=EXCLUDED_SUBS))
    assert [(x[0], x[1]["coverage"]) for x in (none, partial, complete)] == [("UNAVAILABLE", "none"), ("CURRENT", "partial"), ("CURRENT", "complete")]
    priced = [c for c in complete[1]["categories"] if c["status"] == "priced"]
    assert complete[1]["totals"] == {"low_minor": sum(c["low_minor"] for c in priced), "high_minor": sum(c["high_minor"] for c in priced)}
    assert none[1]["totals"] is None and partial[1]["totals"] is None


def test_an_entered_allowance_alone_is_partial_not_none():
    result = build(EMPTY, overrides(allowances={"permits": {"low_minor": 0, "high_minor": 0}}))
    assert (result[0], result[1]["coverage"]) == ("CURRENT", "partial")
    assert result[1]["categories"][4]["low_minor"] == 0  # an entered 0 stays 0


def test_an_all_zero_book_is_a_price_not_missing():
    keys = list(lines_of(build()))
    rows = [{"key": k, "unit": "each" if k.startswith("connection.") else "m2" if k.startswith("assembly.") else "m",
             "material": {"low_minor": 0, "high_minor": 0}, "labor": {"low_minor": 0, "high_minor": 0}} for k in keys]
    allowances = {c: {"low_minor": 0, "high_minor": 0} for c in ("subcontractors", "site_work", "permits")}
    result = build(EMPTY, overrides(rows=rows, allowances=allowances, contingency={"low_bp": 0, "high_bp": 0}))
    assert (result[1]["coverage"], result[1]["totals"]) == ("complete", {"low_minor": 0, "high_minor": 0})


def test_scope_label_in_every_payload():
    for status, payload, _ in (build(EMPTY), build(), build(book_=overrides(allowances=EXCLUDED_SUBS))):
        assert payload["scope"] == {"label": SCOPE, "not_included": NOT_INCLUDED}
        assert payload["assumptions"][0] == {"code": "FRAME_AND_WALLS_ONLY", "message": SCOPE}


def test_payload_never_claims_a_quote_or_a_saving():
    """vs-04.md item 11: the estimate never says cheapest, saving, or guaranteed about itself."""
    text = json.dumps(build(book_=overrides(allowances=EXCLUDED_SUBS))[1]).lower()
    assert not any(word in text for word in ("cheapest", "saving", "guaranteed"))


# --- 8. staleness (§13) -----------------------------------------------------------------------------------------


OTHERS = ("plan2d", "mesh3d", "timber_schedule", "assembly_schedule", "structural_checks", "embodied_carbon")


def test_a_table_switch_stales_only_the_estimate(store):
    test_svc, pid = project(store, TEST)
    before = {t: test_svc.artifacts.get_artifact(pid, t, now=T0) for t in (*OTHERS, "preliminary_estimate")}
    head_id = test_svc.get_project(pid)["head_revision_id"]
    real_svc = service(store, REAL)  # HOMEDESIGN_ESTIMATING_TABLES switched to real
    assert real_svc.artifacts.statuses(pid, head_id) == {**dict.fromkeys(OTHERS, "CURRENT"), "preliminary_estimate": "STALE"}
    after = real_svc.artifacts.get_artifact(pid, "preliminary_estimate", now=at(1))
    assert after["status"] == "CURRENT" and after["payload"]["price_table"]["table"] == "prices"
    assert after["input_fingerprint"] != before["preliminary_estimate"]["input_fingerprint"]
    for t in OTHERS:
        assert real_svc.artifacts.get_artifact(pid, t, now=at(1))["input_fingerprint"] == before[t]["input_fingerprint"]
    assert real_svc.get_project(pid)["head_revision_id"] == head_id and len(real_svc.list_revisions(pid)) == 1  # no revision


def test_a_new_table_version_stales_the_estimate(store):
    svc, pid = project(store, TEST)
    first = get(svc, pid, T0)["input_fingerprint"]
    bumped = table_from({**read_table_file("test-prices"), "version": "2"})
    assert service(store, bumped).artifacts.statuses(pid, svc.get_project(pid)["head_revision_id"])["preliminary_estimate"] == "STALE"
    assert get(service(store, bumped), pid, at(1))["input_fingerprint"] != first


def test_new_overrides_stale_only_the_estimate(store):
    svc, pid = project(store)
    before = {t: svc.artifacts.get_artifact(pid, t, now=T0)["input_fingerprint"] for t in OTHERS}
    svc.set_price_book(pid, overrides(allowances=EXCLUDED_SUBS), actor_id=ACTOR, now=at(1))
    head_id = svc.get_project(pid)["head_revision_id"]
    assert svc.artifacts.statuses(pid, head_id) == {**dict.fromkeys(OTHERS, "CURRENT"), "preliminary_estimate": "STALE"}
    assert get(svc, pid, at(2))["payload"]["coverage"] == "complete"
    assert {t: svc.artifacts.get_artifact(pid, t, now=at(2))["input_fingerprint"] for t in OTHERS} == before


def test_external_inputs_are_the_identities_only():
    from homedesign.estimating.estimate import external_inputs

    row = {"price_book_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "version": 4, "book": overrides()}
    external = external_inputs(row, TEST)
    assert {k: v for k, v in external.items() if not k.startswith("_")} == {
        "price_table": {"table": "test-prices", "version": "1", "test_values": True},
        "overrides": {"price_book_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "price_book_version": 4}}
    assert external_inputs(None, TEST)["overrides"] is None


# --- 10. envelope, 11. determinism, 14. schema ---------------------------------------------------------------------


def test_envelope_generator_version_and_warnings(store):
    svc, pid = project(store)
    env = get(svc, pid, T0)
    assert (env["generator_id"], env["generator_version"], env["suitability"]) == ("estimate-vs01", "4", "preliminary")
    svc.set_price_book(pid, overrides(rows=[{"key": "timber.RAFTER.2x10", "unit": "m", "material": {"low_minor": 1, "high_minor": 1}}]), actor_id=ACTOR, now=at(1))
    assert [w["code"] for w in get(svc, pid, at(1))["warnings"]] == ["PRELIMINARY_UNVERIFIED", "COST_INPUTS_MISSING", "PRICE_ROWS_UNUSED", "TEST_VALUES"]
    message = next(w["message"] for w in get(svc, pid, at(1))["warnings"] if w["code"] == "TEST_VALUES")
    assert message == "Test values, not real data: these prices say nothing about a real building's cost."
    real_svc, real_pid = project(store, REAL)
    assert "TEST_VALUES" not in [w["code"] for w in get(real_svc, real_pid, T0)["warnings"]]


def test_identical_inputs_give_identical_bytes():
    book_ = overrides(allowances=EXCLUDED_SUBS, rows=[{"key": BEAM, "unit": "m", "labor": "included"}])
    assert canonical_json(build(book_=book_)[1]) == canonical_json(build(book_=copy.deepcopy(book_))[1])


@pytest.mark.parametrize("table", [EMPTY, TEST, REAL], ids=["empty", "test", "real"])
def test_payloads_validate_against_the_committed_schema(table):
    for result in (build(table), build(table, overrides(allowances=EXCLUDED_SUBS, labor_excluded={"reason": "own"}))):
        jsonschema.Draft202012Validator({**SCHEMA, "$ref": "#/$defs/PreliminaryEstimatePayload"}).validate(result[1])


def test_legacy_book_schema():
    legacy = {"currency": "USD", "as_of": "2026-11-01", "source": "s", "geography": "g", "rows": [{"key": BEAM, "unit": "m", "unit_price_minor": 4725}]}
    jsonschema.Draft202012Validator({**SCHEMA, "$ref": "#/$defs/LegacyPriceBook"}).validate(legacy)


# --- the setting (§6.4) --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("env", "tables"), [({}, "real"), ({"HOMEDESIGN_ESTIMATING_TABLES": "test"}, "test"), ({"HOMEDESIGN_ESTIMATING_TABLES": " real "}, "real")])
def test_the_setting(env, tables):
    assert EstimatingSettings.from_env(env).tables == tables


@pytest.mark.parametrize("value", ["fake", "TEST", "both"])
def test_an_invalid_setting_refuses_to_start(value, monkeypatch):
    with pytest.raises(EstimatingConfigError):
        EstimatingSettings.from_env({"HOMEDESIGN_ESTIMATING_TABLES": value})
    from homedesign.api.app import create_app
    from homedesign.api.settings import Settings

    monkeypatch.setenv("HOMEDESIGN_ESTIMATING_TABLES", value)
    with pytest.raises(EstimatingConfigError):
        create_app(Settings(preview_key=bytes(32), store="memory"))


def test_tests_default_to_the_test_table(store):
    svc = ProjectService(store, token_key=KEY)  # the default registry reads the environment (conftest: test)
    pid = create(svc).project_id
    assert get(svc, pid, T0)["payload"]["price_table"]["table"] == "test-prices"


def test_amount_minor_is_used_for_both_ends():
    """§7.2: EST-001's exact product, rounded once, half-even, on each end of each range."""
    line = lines_of(build())["timber.KNEE_BRACE.4x6"]
    quantity = line["quantity_value"]
    assert (line["material"]["low_minor"], line["material"]["high_minor"]) == (amount_minor(4000, quantity), amount_minor(6000, quantity))
    assert (line["labor"]["low_minor"], line["labor"]["high_minor"]) == (round(Fraction(5000) * Fraction(quantity)), round(Fraction(10000) * Fraction(quantity)))
