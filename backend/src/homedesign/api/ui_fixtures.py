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
    } | build_proposals()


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
