"""Frontend test fixtures captured from the real services (UI-001 §9, item 4).

The browser client's component tests render these payloads, so they must be exactly what the API
serves for Reference House 001. Regenerate and drift-check like the schemas:

    uv run python -m homedesign.api.ui_fixtures          # write frontend/tests/fixtures/reference-house-001.json
    uv run python -m homedesign.api.ui_fixtures --check  # exit 1 if it is stale
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

from homedesign.ai.limits import SlidingWindowLimiter
from homedesign.ai.scripted import ScriptedEngine
from homedesign.ai.settings import AiSettings
from homedesign.api.app import ai_status
from homedesign.assemblies.schedule import build_assembly_schedule, select_assembly_schedule
from homedesign.dependencies.registry import ARTIFACT_TYPES, default_registry
from homedesign.estimating import EstimatingSettings, table_from
from homedesign.model.canonical import canonical_snapshot
from homedesign.project import MemoryStore, ProjectService, ProposalService, StoreProposalSource

REPO_ROOT = Path(__file__).resolve().parents[4]
FIXTURE_PATH = REPO_ROOT / "frontend" / "tests" / "fixtures" / "reference-house-001.json"

PROJECT_ID = "6f1e2d3c-4b5a-4987-8a6b-5c4d3e2f1a0b"
PRICE_BOOK_ID = "7a2b3c4d-5e6f-4a1b-9c2d-3e4f5a6b7c8d"
ACTOR_ID = "00000000-0000-4000-8000-000000000001"
NOW = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)
KEY = bytes(32)  # fixture-only signing key; tokens in the file are never valid on a real server
BOOK = {
    "format": 2, "currency": "USD", "as_of": "2026-11-01", "source": "Fixture supplier quote", "geography": "Chittenden County, VT",
    # A material point price ("your price") for each timber line (D053), connection type (ART-002 §7), wall layer, and wall
    # framing line (ART-003 §7) of Reference House 001 v3; labor, site work, permits, and contingency from the test price
    # table; subcontractors excluded; so this estimate is complete (EST-002 §7.3). Assembly rows are per square meter.
    "allowances": {"subcontractors": {"excluded": "owner-builder"}, "site_work": None, "permits": None},
    "contingency": None,
    "labor_excluded": None,
    "rows": [
        {"key": key, "unit": "each" if key.startswith("connection.") else "m2" if key.startswith("assembly.") else "m",
         "material": {"low_minor": price, "high_minor": price}, "labor": None, "source": None, "as_of": None, "note": None}
        for key, price in (
            ("assembly.straw-bale.bales", 2200), ("assembly.straw-bale.clay-plaster", 3500), ("assembly.straw-bale.lime-plaster", 4200),
            ("connection.BRIDLE", 6500), ("connection.HOUSED_DOVETAIL", 3800), ("connection.PEGGED_MORTISE_TENON", 4500),
            ("timber.BEAM.8x12", 4725), ("timber.FLOOR_JOIST.4x8", 1200), ("timber.KNEE_BRACE.4x6", 900), ("timber.POST.8x8", 3150),
            ("timber.PRINCIPAL_RAFTER.8x10", 3900), ("timber.PURLIN.6x8", 2350), ("timber.SILL.8x8", 3150),
            ("wallframing.BUCK_HEAD.1.5x18", 1900), ("wallframing.BUCK_JAMB.1.5x18", 1900), ("wallframing.BUCK_SILL.1.5x18", 1900),
        )
    ],
}


# UI-004 §14: test-only declared values, so the browser's thermal display is tested on figures the backend's
# own builder computes. Nothing in a project or the template changes; no value here describes a real material.
TEST_ONLY = {"source": "TEST ONLY: UI-004 fixture value", "date": "2026-11-22", "note": "Not a property of any material."}
TEST_DECLARED = {
    # layer name: (conductivity W/(m·K), resistance m²·K/W, vapor permeance kg/(Pa·s·m²)); one of the first two
    "lime-plaster": (0.7, None, 1.5e-10),
    "bales": (0.06, None, 5.0e-10),
    "clay-plaster": (None, 0.03, 2.0e-10),
}
TEST_FRAMING_CONDUCTIVITY = 0.12


def _declared(value: float | None) -> dict[str, Any] | None:
    return None if value is None else {"value": value} | TEST_ONLY


def declared_schedule(snapshot: Any) -> dict[str, Any]:
    """The created house's assembly schedule with test-only declared values on every layer and framing material."""
    selection = select_assembly_schedule(snapshot)
    for definition in selection["definitions"]:
        for layer in definition["layers"]:
            k, r, permeance = TEST_DECLARED[layer["name"]]
            layer["thermal_conductivity_w_m_k"] = _declared(k)
            layer["thermal_resistance_m2_k_w"] = _declared(r)
            layer["vapor_permeance_kg_pa_s_m2"] = _declared(permeance)
            if layer["framing"] is not None:
                layer["framing"]["framing_thermal_conductivity_w_m_k"] = _declared(TEST_FRAMING_CONDUCTIVITY)
    return build_assembly_schedule(selection)


# EST-002 §6.4: the estimate reads the test price table here, whatever the environment says.
TEST_PRICES = EstimatingSettings("test")
# EST-002 §15.3: an empty table, for the unavailable estimate.
EMPTY_PRICES = table_from({"table": "empty-prices", "version": "1", "test_values": False, "currency": "USD", "region": "Test region",
                           "source": "An empty table fixture (EST-002 §15.3)", "as_of": "2026-12-10", "rows": [], "allowances": [], "contingency": None})


class _Empty:
    def price_table(self):
        return EMPTY_PRICES

    def carbon_table(self):  # ENV-001: the carbon table stays the test one; only the estimate is unpriced here
        return TEST_PRICES.carbon_table()


def _created(project_id: str = PROJECT_ID, *, proposals: bool = False, prices: Any = TEST_PRICES) -> tuple[ProjectService, str]:
    extra = {"proposals": StoreProposalSource()} if proposals else {}
    svc = ProjectService(MemoryStore(), token_key=KEY, project_id_factory=lambda: project_id, registry=default_registry(estimating=prices), **extra)
    created = svc.create_project({"command_id": "00000000-0000-4000-8000-0000000000c1", "type": "CreateReferenceProject", "args": {}}, actor_id=ACTOR_ID, now=NOW)
    return svc, created.revision_id


# UI-005 §14: fixed request keys, so proposal IDs are fixed (D109), and ApplyProposal command IDs.
REQUEST_KEYS = {name: f"00000000-0000-4000-8000-0000000005{index:02d}" for index, name in enumerate((
    "open_move_window", "open_stud_40ft", "open_remove_windows", "open_posts", "invalid_90ft", "repaired_90ft",
    "partial_bathroom", "no_change_bathroom", "rejected_move_window", "out_of_date_remove_windows",
), start=1)}
APPLY_COMMAND_IDS = {name: f"00000000-0000-4000-8000-0000000006{index:02d}" for index, name in enumerate((
    "stud_40ft", "remove_windows", "posts", "move_window", "applied_stud_40ft",
), start=1)}


def _proposal_services() -> tuple[ProjectService, ProposalService, str]:
    """The fixture project, created alike (so its head and record IDs are the fixture's), with the scripted engine."""
    svc, head = _created(proposals=True)
    return svc, ProposalService(svc, engine=ScriptedEngine(), limiter=SlidingWindowLimiter(1000)), head


def _ask(proposals: ProposalService, name: str, text: str, follows: str | None = None) -> dict[str, Any]:
    body = {"request_key": REQUEST_KEYS[name], "request_text": text, "follows_proposal_id": follows}
    status, record = proposals.create(PROJECT_ID, body, actor_id=ACTOR_ID, clock=lambda: NOW)
    assert status == 201, (name, status)
    return record


def _apply(proposal_id: str, base: str, command_name: str) -> dict[str, Any]:
    return {
        "command_id": APPLY_COMMAND_IDS[command_name], "project_id": PROJECT_ID, "base_revision_id": base,
        "type": "ApplyProposal", "args": {"proposal_id": proposal_id},
    }


def build_proposals() -> dict[str, Any]:
    """UI-005 §14: proposal records for every scripted outcome of §12, ApplyProposal previews, candidate views, and the
    history after applying one, from the scripted engine on projects created like the fixture project."""
    svc, proposals, head = _proposal_services()
    preview = lambda command: svc.preview(PROJECT_ID, command, actor_id=ACTOR_ID, now=NOW).body  # noqa: E731
    records: dict[str, Any] = {}
    records["open_move_window"] = _ask(proposals, "open_move_window", "Move the first window 10 cm")
    records["open_stud_40ft"] = _ask(proposals, "open_stud_40ft", "Switch to stud infill and make it 40 feet wide")
    records["open_remove_windows"] = _ask(proposals, "open_remove_windows", "Remove every window")
    records["open_posts"] = _ask(proposals, "open_posts", "Use 10x10 posts")
    records["invalid_90ft"] = _ask(proposals, "invalid_90ft", "Make it 90 feet wide")
    # A two-entry thread: the invalid answer, then its follow-up, a proposal after one repair (D108).
    records["repaired_90ft"] = _ask(proposals, "repaired_90ft", "Make it 90 feet wide, or as wide as allowed", records["invalid_90ft"]["proposal_id"])
    records["partial_bathroom"] = _ask(proposals, "partial_bathroom", "Add a window and a bathroom")
    records["no_change_bathroom"] = _ask(proposals, "no_change_bathroom", "Add a bathroom")
    rejected = _ask(proposals, "rejected_move_window", "Move the first window 10 cm")
    records["rejected_move_window"] = proposals.reject(PROJECT_ID, rejected["proposal_id"], {}, actor_id=ACTOR_ID, now=NOW)
    assert records["invalid_90ft"]["outcome"] == "invalid" and records["repaired_90ft"]["thread_position"] == 2
    previews = {
        name: preview(_apply(records[record]["proposal_id"], head, name))
        for name, record in (("stud_40ft", "open_stud_40ft"), ("remove_windows", "open_remove_windows"), ("posts", "open_posts"),
                             ("move_window", "open_move_window"))
    }
    stud = records["open_stud_40ft"]["proposal_id"]
    views = proposals.views(PROJECT_ID, stud, APPLY_COMMAND_IDS["stud_40ft"], actor_id=ACTOR_ID, now=NOW)
    listing = proposals.list(PROJECT_ID)

    # A second project created alike: the stud infill proposal (the same request key, so the same ID) approved, which
    # leaves a "Remove every window" proposal made before it out of date (head_moved).
    applied_svc, applied_proposals, applied_head = _proposal_services()
    assert applied_head == head
    assert _ask(applied_proposals, "open_stud_40ft", "Switch to stud infill and make it 40 feet wide")["proposal_id"] == stud
    stale = _ask(applied_proposals, "out_of_date_remove_windows", "Remove every window")
    command = _apply(stud, head, "applied_stud_40ft")
    token = applied_svc.preview(PROJECT_ID, command, actor_id=ACTOR_ID, now=NOW).body["preview_token"]
    applied_svc.commit(PROJECT_ID, command, token, actor_id=ACTOR_ID, now=NOW)
    records["applied_stud_40ft"] = applied_proposals.get(PROJECT_ID, stud)
    records["out_of_date_remove_windows"] = applied_proposals.get(PROJECT_ID, stale["proposal_id"])
    assert records["out_of_date_remove_windows"]["superseded_reason"] == "head_moved"

    adapter = type("Identity", (), {"identity": type("Engine", (), {"engine": "anthropic"})()})()  # the adapter's status shape, no key
    return {
        "ai_status_scripted": ai_status(AiSettings(engine="scripted"), ScriptedEngine()),
        "ai_status_anthropic": ai_status(AiSettings(), adapter),
        "ai_status_off": ai_status(AiSettings(), None),
        "proposals": records,
        "proposal_list": listing,
        "apply_preview_stud_40ft": previews["stud_40ft"],
        "apply_preview_remove_windows": previews["remove_windows"],
        "apply_preview_posts": previews["posts"],
        "apply_preview_move_window": previews["move_window"],
        "proposal_views_stud_40ft": views,
        "revisions_with_proposal": applied_svc.list_revisions(PROJECT_ID),
    }


def build() -> dict[str, Any]:
    svc, head = _created()
    art = lambda kind: svc.artifacts.get_artifact(PROJECT_ID, kind, now=NOW)  # noqa: E731
    envelopes = {kind: art(kind) for kind in ARTIFACT_TYPES}
    snapshot = json.loads(canonical_snapshot(svc.get_revision(PROJECT_ID, head)))
    footprint = next(e for e in snapshot["entities"] if e["kind"] == "Footprint")
    width_command = {
        "command_id": "00000000-0000-4000-8000-0000000000c2", "project_id": PROJECT_ID, "base_revision_id": head,
        "type": "SetFootprintDimensions", "args": {"width_m": 12.192, "depth_m": footprint["depth_m"]},
    }
    preview = svc.preview(PROJECT_ID, width_command, actor_id=ACTOR_ID, now=NOW).body
    # UI-003 §11: a frame change (eave braces off) and a connection-type change, from the created house.
    frame = next(e for e in snapshot["entities"] if e["kind"] == "FrameSystem")
    frame_command = {
        "command_id": "00000000-0000-4000-8000-0000000000c3", "project_id": PROJECT_ID, "base_revision_id": head,
        "type": "SetFrameParameters", "args": frame["parameters"] | {"knee_braces_eave": False},
    }
    frame_preview = svc.preview(PROJECT_ID, frame_command, actor_id=ACTOR_ID, now=NOW).body
    type_command = {
        "command_id": "00000000-0000-4000-8000-0000000000c4", "project_id": PROJECT_ID, "base_revision_id": head,
        "type": "SetConnectionType", "args": {"junction_class": "joist-beam", "connection_type": "JOIST_HANGER"},
    }
    type_preview = svc.preview(PROJECT_ID, type_command, actor_id=ACTOR_ID, now=NOW).body
    # UI-004 §14: SetWallAssembly to stud infill, and re-identifying y1 (removed, then a new line at 0.5).
    systems = [e for e in snapshot["entities"] if e["kind"] == "WallSystem"]
    stud = next(e for e in snapshot["entities"] if e["kind"] == "AssemblyDefinition" and e["family"] == "STUD_INFILL")
    assert systems and systems[0]["default_assembly_definition_id"] != stud["id"]
    assembly_command = {
        "command_id": "00000000-0000-4000-8000-0000000000c5", "project_id": PROJECT_ID, "base_revision_id": head,
        "type": "SetWallAssembly", "args": {"assembly_definition_id": stud["id"]},
    }
    assembly_preview = svc.preview(PROJECT_ID, assembly_command, actor_id=ACTOR_ID, now=NOW).body
    grid = next(e for e in snapshot["entities"] if e["kind"] == "TimberGrid")
    y_first, y_last = grid["y_lines"][0], grid["y_lines"][-1]
    reidentify_command = {
        "command_id": "00000000-0000-4000-8000-0000000000c6", "project_id": PROJECT_ID, "base_revision_id": head,
        "type": "SetTimberGrid",
        "args": {"x_lines": grid["x_lines"], "y_lines": [y_first, {"fraction": 0.5}, y_last]},
    }
    reidentify_preview = svc.preview(PROJECT_ID, reidentify_command, actor_id=ACTOR_ID, now=NOW).body
    declared = declared_schedule(svc.get_revision(PROJECT_ID, head))
    # The stud infill envelopes come from a second, identical project, so this one's head and history stay as captured.
    studs, studs_head = _created()
    token = studs.preview(PROJECT_ID, assembly_command, actor_id=ACTOR_ID, now=NOW).body["preview_token"]
    studs.commit(PROJECT_ID, assembly_command, token, actor_id=ACTOR_ID, now=NOW)
    assert studs_head == head
    stud_infill_envelopes = {kind: studs.artifacts.get_artifact(PROJECT_ID, kind, now=NOW) for kind in ARTIFACT_TYPES}
    manifest = svc.artifacts.manifest(PROJECT_ID)
    unpriced, _ = _created(prices=_Empty())
    estimate_unavailable = unpriced.artifacts.get_artifact(PROJECT_ID, "preliminary_estimate", now=NOW)
    with patch("homedesign.project.service.uuid.uuid4", return_value=uuid.UUID(PRICE_BOOK_ID)):  # random in production
        svc.set_price_book(PROJECT_ID, BOOK, actor_id=ACTOR_ID, now=NOW)
    return {
        "_note": "Generated by `uv run python -m homedesign.api.ui_fixtures` (UI-001 §9). Do not edit by hand.",
        "project": svc.get_project(PROJECT_ID) | {"permissions": ["read", "write"]},
        "revisions": svc.list_revisions(PROJECT_ID),
        "snapshot": snapshot,
        "manifest": manifest,
        "envelopes": envelopes,
        "estimate_complete": art("preliminary_estimate"),
        "estimate_unavailable": estimate_unavailable,
        "price_book": svc.get_price_book(PROJECT_ID),
        "width_command": width_command,
        "width_preview": preview,
        "frame_command": frame_command,
        "frame_preview": frame_preview,
        "type_command": type_command,
        "type_preview": type_preview,
        "assembly_command": assembly_command,
        "assembly_preview": assembly_preview,
        "stud_infill_envelopes": stud_infill_envelopes,
        "reidentify_command": reidentify_command,
        "reidentify_preview": reidentify_preview,
        "assembly_schedule_declared": {
            "_note": "TEST ONLY (UI-004 §14): the created house's assembly schedule payload, built by the backend's builder with "
                     "test-only declared values on every layer and framing material. No project or template carries these values.",
            "payload": declared,
        },
    } | build_proposals() | build_site_and_results() | {"ui007": build_alternatives()}


# UI-006 §16: the site, the checks with the test analysis tables, carbon, and the full books.
SITE_POINTS = {
    "site_found": {"latitude": 44.2622, "longitude": -72.5809},  # D142's test site (stand-in: 50 psf, 150 m)
    "site_case_study": {"latitude": 44.5438, "longitude": -72.8143},  # stand-in: case study
    "site_alaska": {"latitude": 61.2176, "longitude": -149.8953},  # stand-in: Alaska's local values
    "site_service_failed": {"latitude": 0.0, "longitude": 0.0},  # stand-in: a service failure
}
CARBON_BOOK_ID = "8b3c4d5e-6f7a-4b2c-8d3e-4f5a6b7c8d9e"
FULL_BOOK = {
    "format": 2, "currency": "USD", "as_of": "2026-12-01", "source": "Fixture framer quote", "geography": "Addison County, VT",
    # Every part of a format 2 book (EST-002 §7.3): a material range, a labor price, labor included, an unused row, each
    # allowance shape, a contingency override, and the labor exclusion.
    "rows": [
        {"key": "timber.POST.8x8", "unit": "m", "material": {"low_minor": 3000, "high_minor": 3300}, "labor": {"low_minor": 1500, "high_minor": 1500},
         "source": "Framer quote #7", "as_of": "2026-11-30", "note": None},
        {"key": "timber.BEAM.8x12", "unit": "m", "material": {"low_minor": 4725, "high_minor": 4725}, "labor": "included",
         "source": None, "as_of": None, "note": None},
        {"key": "timber.RETIRED.2x2", "unit": "m", "material": {"low_minor": 100, "high_minor": 100}, "labor": None,
         "source": None, "as_of": None, "note": "kept: matches no line"},
    ],
    "allowances": {"subcontractors": {"excluded": "owner-builder"}, "site_work": {"low_minor": 500000, "high_minor": 800000, "source": "Excavator estimate"},
                   "permits": None},
    "contingency": {"low_bp": 1000, "high_bp": 1500, "source": "Our own margin"},
    "labor_excluded": {"reason": "We build it ourselves"},
}
CARBON_BOOK = {
    "format": 1, "as_of": "2026-12-01", "source": "Fixture EPD set",
    "materials": [
        {"material": "Straw", "unit": "kg", "density_kg_m3": 110, "fossil": {"low_g": 90, "high_g": 120}, "biogenic": {"low_g": 1300, "high_g": 1300},
         "source": "Fixture straw EPD", "as_of": "2026-11-15", "note": None},
        {"material": "Eastern white pine", "unit": "m3", "fossil": {"low_g": 110000, "high_g": 110000}, "biogenic": None,
         "source": None, "as_of": None, "note": None},
        {"material": "Retired material", "unit": "m3", "fossil": {"low_g": 1000, "high_g": 1000}, "biogenic": None,
         "source": None, "as_of": None, "note": "kept: matches no material"},
    ],
    "connections": [
        {"connection_type": "BRIDLE", "unit": "each", "fossil": {"low_g": 2000, "high_g": 3000}, "biogenic": None,
         "source": None, "as_of": None, "note": None},
    ],
}
EMPTY_CARBON = {"table": "empty-carbon", "version": "1", "test_values": False, "boundary": "A1-A3", "region": "Test region",
                "source": "An empty table fixture (UI-006 §16)", "as_of": "2026-12-10", "materials": [], "connections": []}


class _Carbon:
    """The test price table with another carbon table: empty (unavailable), or the test one without straw (partial)."""

    def __init__(self, without_straw: bool = False) -> None:
        self.without_straw = without_straw

    def price_table(self):
        return TEST_PRICES.price_table()

    def carbon_table(self):
        from homedesign.estimating.carbon_tables import CARBON_FILES, carbon_table_from
        from homedesign.estimating.tables import read_table_file

        if not self.without_straw:
            return carbon_table_from(EMPTY_CARBON)
        data = read_table_file(CARBON_FILES["test"])
        return carbon_table_from(data | {"table": "test-carbon-without-straw", "materials": [m for m in data["materials"] if m["material"] != "Straw"]})


def _site_lookup(configured: bool = True) -> Any:
    from homedesign.site.limits import SlidingWindowLimiter as SiteLimiter
    from homedesign.site.lookup import SiteLookup
    from homedesign.site.providers import NoElevationProvider, NoSnowProvider
    from homedesign.site.standin import StandinElevationProvider, StandinSnowProvider

    if configured:
        return SiteLookup(StandinSnowProvider(), StandinElevationProvider(), SiteLimiter(1000), lookups_per_hour=1000)
    return SiteLookup(NoSnowProvider(), NoElevationProvider(), SiteLimiter(1000), lookups_per_hour=1000)


def _checked(configured: bool = True, prices: Any = TEST_PRICES) -> ProjectService:
    from homedesign.analysis.settings import AnalysisSettings

    svc = ProjectService(MemoryStore(), token_key=KEY, project_id_factory=lambda: PROJECT_ID,
                         registry=default_registry(analysis=AnalysisSettings("test"), estimating=prices), site=_site_lookup(configured))
    svc.create_project({"command_id": "00000000-0000-4000-8000-0000000000c1", "type": "CreateReferenceProject", "args": {}}, actor_id=ACTOR_ID, now=NOW)
    return svc


def _route_errors() -> dict[str, Any]:
    """The 429 and 422 bodies the site, price-book, and carbon-book routes give (UI-006 §16), through the application."""
    from fastapi.testclient import TestClient

    from homedesign.api.app import create_app
    from homedesign.api.settings import Settings
    from homedesign.site.limits import SlidingWindowLimiter as SiteLimiter
    from homedesign.site.lookup import SiteLookup
    from homedesign.site.standin import StandinElevationProvider, StandinSnowProvider

    lookup = SiteLookup(StandinSnowProvider(), StandinElevationProvider(), SiteLimiter(1), lookups_per_hour=1)
    app = create_app(Settings(preview_key=KEY, store="memory", dev_tokens={"fixture": ACTOR_ID}), site_lookup=lookup,
                     project_id_factory=lambda: PROJECT_ID, clock=lambda: NOW, ai_engine=None)
    client = TestClient(app, headers={"Authorization": "Bearer fixture"})
    client.post("/api/v1/projects", json={"command_id": "00000000-0000-4000-8000-0000000000c1", "type": "CreateReferenceProject", "args": {}})
    site = f"/api/v1/projects/{PROJECT_ID}/site"
    out: dict[str, Any] = {}
    reply = client.put(site, json={"latitude": 91, "longitude": "east"})
    out["site_422"] = {"status": reply.status_code, "body": _without_request_id(reply.json())}
    assert client.put(site, json=SITE_POINTS["site_found"]).status_code == 200
    reply = client.put(site, json={"latitude": 45.0, "longitude": -72.0})
    out["site_429"] = {"status": reply.status_code, "retry_after": reply.headers["retry-after"], "body": _without_request_id(reply.json())}
    bad_book = FULL_BOOK | {"rows": [FULL_BOOK["rows"][0] | {"labor": {"low_minor": 2000, "high_minor": 1000}}],
                            "allowances": {"site_work": {"excluded": ""}}}
    reply = client.put(f"/api/v1/projects/{PROJECT_ID}/price-book", json=bad_book)
    out["price_book_422"] = {"status": reply.status_code, "body": _without_request_id(reply.json())}
    bad_carbon = CARBON_BOOK | {"materials": [CARBON_BOOK["materials"][0] | {"density_kg_m3": None}]}
    reply = client.put(f"/api/v1/projects/{PROJECT_ID}/carbon-book", json=bad_carbon)
    out["carbon_book_422"] = {"status": reply.status_code, "body": _without_request_id(reply.json())}
    assert {v["status"] for v in out.values()} == {422, 429}, {k: v["status"] for k, v in out.items()}
    return out


def _without_request_id(body: dict[str, Any]) -> dict[str, Any]:
    return body | {"error": body["error"] | {"request_id": "00000000-0000-4000-8000-0000000000e1"}}


def build_site_and_results() -> dict[str, Any]:
    """UI-006 §16: the site's status and results, the checks with the test tables, carbon, and full books."""
    svc = _checked()
    art = lambda kind: svc.artifacts.get_artifact(PROJECT_ID, kind, now=NOW)  # noqa: E731
    out: dict[str, Any] = {"site_lookup_standin": svc.site_status(), "site_lookup_none": _checked(False).site_status()}
    out["checks_no_site"] = art("structural_checks")
    out["carbon_complete"] = art("embodied_carbon")
    out["estimate_checked"] = art("preliminary_estimate")
    for name in ("site_case_study", "site_service_failed", "site_alaska", "site_found"):
        out[name] = svc.set_site(PROJECT_ID, SITE_POINTS[name], actor_id=ACTOR_ID, now=NOW)
        if name == "site_alaska":
            out["checks_alaska"] = art("structural_checks")
    out["checks_test_site"] = art("structural_checks")
    out["site_not_configured"] = _checked(False).set_site(PROJECT_ID, SITE_POINTS["site_found"], actor_id=ACTOR_ID, now=NOW)
    with patch("homedesign.project.service.uuid.uuid4", return_value=uuid.UUID(PRICE_BOOK_ID)):
        svc.set_price_book(PROJECT_ID, FULL_BOOK, actor_id=ACTOR_ID, now=NOW)
    out["price_book_full"] = svc.get_price_book(PROJECT_ID)
    out["estimate_full_book"] = art("preliminary_estimate")
    with patch("homedesign.project.service.uuid.uuid4", return_value=uuid.UUID(CARBON_BOOK_ID)):
        svc.set_carbon_book(PROJECT_ID, CARBON_BOOK, actor_id=ACTOR_ID, now=NOW)
    out["carbon_book"] = svc.get_carbon_book(PROJECT_ID)
    out["carbon_with_book"] = art("embodied_carbon")
    out["carbon_unavailable"] = _checked(prices=_Carbon()).artifacts.get_artifact(PROJECT_ID, "embodied_carbon", now=NOW)
    out["carbon_partial"] = _checked(prices=_Carbon(without_straw=True)).artifacts.get_artifact(PROJECT_ID, "embodied_carbon", now=NOW)
    return out | _route_errors()


# UI-007 §17: alternatives, the comparison, targets, and the data readiness list, through the application (so every body is
# exactly as served), on D142's test data: the test tables, the test site, and a price book with no rows and subcontractors
# excluded (ALT-001 §14). Fixed request keys give fixed alternative IDs (D109).
ALT_KEYS = {name: f"00000000-0000-4000-8000-0000000007{index:02d}" for index, name in enumerate((
    "a", "b", "kept_proposal", "kept", "limit", "user", "append_window", "append_noop", "append_conflict", "append_rejected",
    "remove_last", "recreate_a", "not_offered", "keep_again", "append_closed", "x", "x_window", "recreate_x",
), start=1)}
ALT_COMMAND_IDS = {name: f"00000000-0000-4000-8000-0000000008{index:02d}" for index, name in enumerate((
    "apply_a", "apply_kept", "apply_b", "undo_b", "head_window",
), start=1)}
CASE_B_BOOK = {"format": 2, "currency": "USD", "as_of": "2026-12-01", "source": "Owner's book", "geography": "Test", "rows": [],
               "allowances": {"subcontractors": {"excluded": "owner-builder"}}}  # EST-002 §15.1 case B
TARGETS = {"format": 1, "budget": {"currency": "USD", "amount_minor": 16_000_000}, "carbon_kg": 10_400, "wall_u_value_w_m2_k": 0.2}  # ALT-001 §14.5
TARGETS_ID = "9c4d5e6f-7a8b-4c3d-9e4f-5a6b7c8d9e0f"
L1_WALL = "wall/axis-y/x3/y1-y2/level-1"  # room for a second window (ALT-001's tests)
FT = 0.3048


def _alt_client(*, tables: str = "test", book: bool = True, site: bool = True) -> Any:
    from fastapi.testclient import TestClient

    from homedesign.analysis.settings import AnalysisSettings
    from homedesign.api.app import create_app
    from homedesign.api.settings import Settings

    app = create_app(Settings(preview_key=KEY, store="memory", dev_tokens={"fixture": ACTOR_ID}), site_lookup=_site_lookup(),
                     project_id_factory=lambda: PROJECT_ID, clock=lambda: NOW, ai_engine=ScriptedEngine(), ai_limiter=SlidingWindowLimiter(1000),
                     analysis_settings=AnalysisSettings(tables), estimating_settings=EstimatingSettings(tables))
    client = TestClient(app, headers={"Authorization": "Bearer fixture"})
    assert client.post("/api/v1/projects", json={"command_id": "00000000-0000-4000-8000-0000000000c1", "type": "CreateReferenceProject",
                                                 "args": {}}).status_code == 201
    if book:
        with patch("homedesign.project.service.uuid.uuid4", return_value=uuid.UUID(PRICE_BOOK_ID)):
            assert client.put(f"/api/v1/projects/{PROJECT_ID}/price-book", json=CASE_B_BOOK).status_code == 201
    if site:
        assert client.put(f"/api/v1/projects/{PROJECT_ID}/site", json=SITE_POINTS["site_found"]).status_code == 200
    return client


def _ok(reply: Any, *statuses: int) -> Any:
    assert reply.status_code in (statuses or (200,)), (reply.status_code, reply.text)
    return reply.json()


def _refused(reply: Any, status: int = 422) -> dict[str, Any]:
    assert reply.status_code == status, (reply.status_code, reply.text)
    return {"status": reply.status_code, "body": _without_request_id(reply.json())}


def _window(wall_id: str, offset: float = 9 * FT) -> dict[str, Any]:
    return {"type": "AddOpening", "args": {"wall_id": wall_id, "opening_kind": "WINDOW", "width_m": 1 * FT, "height_m": 1 * FT,
                                           "sill_height_m": 6 * FT, "offset_m": offset}}


def build_head() -> str:
    return _created()[1]


def build_alternatives() -> dict[str, Any]:
    """UI-007 §17: records for each origin and status, the comparisons of ALT-001 §14, A's candidate, ApplyAlternative's
    previews, the history after choosing B and undoing it, the targets, data readiness, and the 409 and 422 bodies."""
    client = _alt_client()
    base = f"/api/v1/projects/{PROJECT_ID}"
    alts = f"{base}/alternatives"
    out: dict[str, Any] = {}
    head = _ok(client.get(base))["head_revision_id"]
    snapshot = _ok(client.get(f"{base}/revisions/{head}"))
    wall = next(e["id"] for e in snapshot["entities"] if e["kind"] == "Wall" and e["generation_key"] == L1_WALL)
    stud = next(e["id"] for e in snapshot["entities"] if e["kind"] == "AssemblyDefinition" and e["family"] == "STUD_INFILL")
    create = lambda key, origin, label=None: client.post(alts, json={"request_key": ALT_KEYS[key], "label": label, "origin": origin})  # noqa: E731

    out["alternative_list_empty"] = _ok(client.get(alts))
    out["ready_made_offers"] = _ok(client.get(f"{alts}/ready-made"))
    out["readiness_test"] = _ok(client.get(f"{base}/data-readiness"))
    out["targets_none"] = _ok(client.get(f"{base}/targets"))
    out["comparison_current"] = _ok(client.get(f"{base}/comparison", params={"alternatives": ""}))
    out["error_ready_made_not_offered"] = _refused(create("not_offered", {"kind": "ready_made", "ready_made": "traditional_connections"},
                                                          "All traditional connections"))
    out["error_targets"] = _refused(client.put(f"{base}/targets", json=TARGETS | {"carbon_kg": 0, "wall_u_value_w_m2_k": 11}))
    with patch("homedesign.project.comparison.uuid.uuid4", return_value=uuid.UUID(TARGETS_ID)):
        out["targets_set"] = _ok(client.put(f"{base}/targets", json=TARGETS), 201)
    out["targets"] = _ok(client.get(f"{base}/targets"))

    offers = {o["kind"]: o for o in out["ready_made_offers"]["offers"]}
    a = _ok(create("a", {"kind": "ready_made", "ready_made": "other_wall_assembly"}, offers["other_wall_assembly"]["label"]), 201)
    b = _ok(create("b", {"kind": "ready_made", "ready_made": "engineered_connections"}, offers["engineered_connections"]["label"]), 201)
    out["alternative_a"], out["alternative_b"] = a, b
    a_id, b_id = a["alternative_id"], b["alternative_id"]
    out["comparison_ab"] = _ok(client.get(f"{base}/comparison"))
    out["comparison_b"] = _ok(client.get(f"{base}/comparison", params={"alternatives": b_id}))
    out["alternative_a_snapshot"] = _ok(client.get(f"{alts}/{a_id}/snapshot"))
    out["alternative_a_views"] = _ok(client.get(f"{alts}/{a_id}/views"))
    out["alternative_a_artifacts"] = {kind: _ok(client.get(f"{alts}/{a_id}/artifacts/{kind}", params={"version": "1"}))
                                      for kind in ("timber_schedule", "assembly_schedule", "preliminary_estimate", "structural_checks", "embodied_carbon")}
    apply = lambda name, aid, version=1: {"command_id": ALT_COMMAND_IDS[name], "project_id": PROJECT_ID, "base_revision_id": head,  # noqa: E731
                                          "type": "ApplyAlternative", "args": {"alternative_id": aid, "version": version}}
    out["apply_preview_a"] = _ok(client.post(f"{base}/commands/preview", json=apply("apply_a", a_id)))

    # Keeping a proposal (the third open alternative), then the limit.
    proposal = _ok(client.post(f"{base}/proposals", json={"request_key": ALT_KEYS["kept_proposal"], "request_text": "Switch to stud infill and make it 40 feet wide",
                                                        "follows_proposal_id": None}), 201)
    out["proposal_open"] = proposal
    kept = _ok(create("kept", {"kind": "proposal", "proposal_id": proposal["proposal_id"]}), 201)
    out["alternative_kept"] = kept
    out["proposal_kept"] = _ok(client.get(f"{base}/proposals/{proposal['proposal_id']}"))
    out["apply_preview_kept"] = _ok(client.post(f"{base}/commands/preview", json=apply("apply_kept", kept["alternative_id"])))
    out["error_alternative_limit"] = _refused(create("limit", {"kind": "user"}, "Alternative 4"))
    out["alternative_kept_discarded"] = _ok(client.post(f"{alts}/{kept['alternative_id']}/discard", json={}))
    out["error_proposal_not_open"] = _refused(create("keep_again", {"kind": "proposal", "proposal_id": proposal["proposal_id"]}))

    # A user alternative: append a routine step, a no-op, a stale version, a refused step; preview a consequential one; remove the last.
    user = _ok(create("user", {"kind": "user"}, "Alternative 4"), 201)
    u = f"{alts}/{user['alternative_id']}"
    out["alternative_user"] = user
    out["alternative_step_preview"] = _ok(client.post(f"{u}/steps/preview", json={"version": 1, "step": {"type": "SetWallAssembly",
                                                                                                         "args": {"assembly_definition_id": stud}}}))
    out["alternative_user_appended"] = _ok(client.post(f"{u}/steps", json={"request_key": ALT_KEYS["append_window"], "version": 1, "step": _window(wall)}), 201)
    out["error_step_noop"] = _refused(client.post(f"{u}/steps", json={
        "request_key": ALT_KEYS["append_noop"], "version": 2,
        "step": {"type": "SetConnectionType", "args": {"junction_class": "post-beam", "connection_type": "PEGGED_MORTISE_TENON"}}}))
    out["error_version_conflict"] = _refused(client.post(f"{u}/steps", json={"request_key": ALT_KEYS["append_conflict"], "version": 1,
                                                                              "step": _window(wall, 1 * FT)}), 409)
    out["error_step_rejected"] = _refused(client.post(f"{u}/steps", json={"request_key": ALT_KEYS["append_rejected"], "version": 2,
                                                                           "step": _window(wall, 9 * FT)}))
    out["alternative_user_removed"] = _ok(client.post(f"{u}/steps/remove-last", json={"request_key": ALT_KEYS["remove_last"], "version": 2}), 201)

    # Choosing B: one revision, marked; A and the user's become out of date; then recreate A, and undo.
    preview = _ok(client.post(f"{base}/commands/preview", json=apply("apply_b", b_id)))
    out["apply_preview_b"] = preview
    out["commit_choose_b"] = _ok(client.post(f"{base}/commands/commit", json={"command": apply("apply_b", b_id), "preview_token": preview["preview_token"]}), 201)
    out["revisions_after_choose_b"] = _ok(client.get(f"{base}/revisions"))["revisions"]
    out["alternative_b_chosen"] = _ok(client.get(f"{alts}/{b_id}"))
    out["alternative_a_out_of_date"] = _ok(client.get(f"{alts}/{a_id}"))
    out["error_not_open"] = _refused(client.post(f"{alts}/{b_id}/steps", json={"request_key": ALT_KEYS["append_closed"], "version": 1, "step": _window(wall)}))
    out["alternative_a_recreated"] = _ok(client.post(f"{alts}/{a_id}/recreate", json={"request_key": ALT_KEYS["recreate_a"], "label": None}), 201)
    out["alternative_list"] = _ok(client.get(alts))
    chosen = out["commit_choose_b"]["revision_id"]
    undo = {"command_id": ALT_COMMAND_IDS["undo_b"], "project_id": PROJECT_ID, "base_revision_id": chosen, "type": "UndoToRevision",
            "args": {"target_revision_id": head}}
    token = _ok(client.post(f"{base}/commands/preview", json=undo))["preview_token"]
    _ok(client.post(f"{base}/commands/commit", json={"command": undo, "preview_token": token}), 201)
    out["revisions_after_undo"] = _ok(client.get(f"{base}/revisions"))["revisions"]

    # No price book: every cost partial, "lowest cost" missing information (ALT-001 §14.6).
    unpriced = _alt_client(book=False)
    for key, kind in (("a", "other_wall_assembly"), ("b", "engineered_connections")):
        _ok(unpriced.post(alts, json={"request_key": ALT_KEYS[key], "label": offers[kind]["label"], "origin": {"kind": "ready_made", "ready_made": kind}}), 201)
    out["comparison_missing"] = _ok(unpriced.get(f"{base}/comparison"))

    # A recreate refused: the alternative's window and the same window committed on the current design overlap.
    refusing = _alt_client()
    x = _ok(refusing.post(alts, json={"request_key": ALT_KEYS["x"], "label": "One more window", "origin": {"kind": "user"}}), 201)
    _ok(refusing.post(f"{alts}/{x['alternative_id']}/steps", json={"request_key": ALT_KEYS["x_window"], "version": 1, "step": _window(wall)}), 201)
    window = {"command_id": ALT_COMMAND_IDS["head_window"], "project_id": PROJECT_ID, "base_revision_id": head} | _window(wall)
    _ok(refusing.post(f"{base}/commands/commit", json={"command": window, "preview_token": None}), 201)
    out["alternative_x_out_of_date"] = _ok(refusing.get(f"{alts}/{x['alternative_id']}"))
    out["error_recreate_refused"] = _refused(refusing.post(f"{alts}/{x['alternative_id']}/recreate", json={"request_key": ALT_KEYS["recreate_x"], "label": None}))

    # Data readiness on the real tables, with no books and no site (ALT-001's 52 items).
    out["readiness_real"] = _ok(_alt_client(tables="real", book=False, site=False).get(f"{base}/data-readiness"))
    assert out["revisions_after_choose_b"][-1]["alternative_id"] == b_id and out["alternative_a_out_of_date"]["status"] == "out_of_date"
    assert out["error_proposal_not_open"]["body"]["error"]["details"][0]["code"] == "PROPOSAL_NOT_OPEN"
    assert head == build_head(), "the alternatives' project must have the fixture project's head"
    assert len(out["readiness_real"]["items"]) == 52 and out["readiness_test"]["items"] == []
    return out


def render() -> str:
    return json.dumps(build(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    text = render()
    if "--check" in args:
        current = FIXTURE_PATH.read_text(encoding="utf-8") if FIXTURE_PATH.exists() else ""
        if current != text:
            print(f"{FIXTURE_PATH} is out of date; run without --check to regenerate.", file=sys.stderr)
            return 1
        return 0
    FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE_PATH.write_text(text, encoding="utf-8")
    print(f"Wrote {FIXTURE_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
