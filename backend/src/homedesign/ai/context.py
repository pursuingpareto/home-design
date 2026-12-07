"""What the engine receives about the project (D096; AI-001 §6). The format is ai-proposals.md §4.

``build_context`` takes a snapshot and nothing else, so it cannot read the price book, other projects,
actor identities, tokens, or audit rows. Labels and other text from the project are carried as JSON
values; the prompt tells the engine they are data, not instructions (vs-03.md §5).
"""

from __future__ import annotations

import copy
from collections import Counter
from functools import cache
from typing import Any

from homedesign.assemblies.walls import elevation_side
from homedesign.model import connections as conn
from homedesign.model import limits
from homedesign.model.commands import PROPOSAL_STEP_ADAPTER
from homedesign.model.schema import Snapshot

from .engine import EngineContext

CONTEXT_FORMAT = "ai-context-1"  # changes with any change to the format; versioned with the prompt (§7.3)

# Generated records: summarized by count, never listed (D096). No command edits one directly.
GENERATED_KINDS = frozenset({"TimberMember", "Connection", "Wall", "WallFramingPiece"})

# One line per proposable step type (D092). The schema says the argument types; this says what they do.
STEP_DESCRIPTIONS: dict[str, str] = {
    "SetFootprintDimensions": "Set the footprint's width_m (along X) and depth_m (along Y). Grid lines keep their fractions, so bays scale with the footprint.",
    "SetStoryHeights": "Set story_heights_m = [level 0 story height, level 1 story height]; level 1's elevation becomes the first value.",
    "SetGableRoofParameters": "Set the gable roof's pitch_rad (radians) and eave_overhang_m.",
    "SetTimberGrid": "Replace both grid axes' lines. Each line is {id, fraction} to keep (and move) an existing line or {fraction} to add one; unlisted lines are removed; fractions strictly ascending, first 0 and last 1.",
    "SetMemberSection": "Set the section of every member of one role (POST, BEAM, SILL, FLOOR_JOIST, PRINCIPAL_RAFTER, PURLIN, KNEE_BRACE); never a single member.",
    "SetFrameParameters": "Replace all five frame parameters: joist_spacing_m, purlins_per_slope, knee_brace_leg_m, knee_braces_level_1, knee_braces_eave.",
    "SetConnectionType": "Set the connection type of every connection of one junction class, to a type the connection catalog allows for that class.",
    "AddSection": "Add a rectangular section to the project's catalog (nominal_label unique in the project). It changes no member; use SetMemberSection to apply it.",
    "SetWallAssembly": "Set the one wall assembly used by every wall, by assembly definition ID.",
    "AddOpening": "Add a WINDOW or DOOR rough opening to one wall: width_m, height_m, sill_height_m (0 for a door), and offset_m from the wall's start post axis.",
    "SetOpening": "Replace one opening's width_m, height_m, sill_height_m, and offset_m; its kind and wall do not change.",
    "RemoveOpening": "Remove one opening and its framing.",
}
STEP_REFERENCES = (
    'In place of a UUID argument (section_id, assembly_definition_id, wall_id, opening_id), a step may write {"created_by_step": j}: '
    "the record that step j (zero-based, earlier in the same proposal) created. Only AddSection and AddOpening steps create a record "
    "that a later step may name this way (D101). Generated records (members, connections, walls, wall framing) cannot be named this way."
)


def _range(name: str, low: float | int, high: float | int, unit: str, source: str) -> dict[str, Any]:
    return {"name": name, "min": low, "max": high, "unit": unit, "source": source}


# The supported ranges that bound step arguments, inclusive (D032, D034, D077, MODEL-005 §5, D092).
# Supported configuration, not structural or code limits.
RANGES: tuple[dict[str, Any], ...] = (
    _range("footprint width_m and depth_m", limits.FOOTPRINT_MIN_M, limits.FOOTPRINT_MAX_M, "m", "D032"),
    _range("grid bay length (between adjacent lines)", limits.BAY_MIN_M, limits.BAY_MAX_M, "m", "D032"),
    _range("grid lines per axis", limits.GRID_STATIONS_MIN, limits.GRID_STATIONS_MAX, "count", "D032"),
    _range("roof pitch_rad", limits.PITCH_MIN_RAD, limits.PITCH_MAX_RAD, "rad", "D032"),
    _range("roof eave_overhang_m", 0.0, limits.EAVE_OVERHANG_MAX_M, "m", "D032"),
    _range("levels", limits.LEVEL_COUNT, limits.LEVEL_COUNT, "count", "D034"),
    _range("story height", limits.STORY_HEIGHT_MIN_M, limits.STORY_HEIGHT_MAX_M, "m", "D034"),
    _range("joist_spacing_m", limits.JOIST_SPACING_MIN_M, limits.JOIST_SPACING_MAX_M, "m", "MODEL-005 §5"),
    _range("purlins_per_slope", 0, limits.PURLINS_PER_SLOPE_MAX, "count", "MODEL-005 §5"),
    _range("knee_brace_leg_m", limits.KNEE_BRACE_LEG_MIN_M, limits.KNEE_BRACE_LEG_MAX_M, "m", "MODEL-005 §5"),
    _range("assembly stud spacing", limits.STUD_SPACING_MIN_M, limits.STUD_SPACING_MAX_M, "m", "D077"),
    _range("assembly girt count", 0, limits.GIRT_COUNT_MAX, "count", "D077"),
    _range("steps in one proposal", 1, limits.PROPOSAL_MAX_STEPS, "count", "D092"),
)


@cache
def _catalogs() -> dict[str, Any]:
    """The step and connection catalogs: the same for every project and request (§6, §7.3)."""
    return {
        "format": CONTEXT_FORMAT,
        "step_catalog": {
            "schema": PROPOSAL_STEP_ADAPTER.json_schema(),
            "steps": dict(STEP_DESCRIPTIONS),
            "step_references": STEP_REFERENCES,
        },
        "connection_catalog": {
            "version": conn.CATALOG_VERSION,
            "junction_classes": {c: {"default": conn.DEFAULTS[c], "alternative": conn.ALTERNATIVES[c]} for c in conn.JUNCTION_CLASSES},
            "types": dict(conn.DESCRIPTIONS),
        },
    }


def catalogs() -> dict[str, Any]:
    return copy.deepcopy(_catalogs())


def build_context(head: Snapshot) -> EngineContext:
    """The context for a request on ``head`` (D096): a pure function of the snapshot."""
    value = head.model_dump(mode="json")
    entities = value["entities"]
    authored = [e for e in entities if e["kind"] not in GENERATED_KINDS]
    counts = Counter(e["kind"] for e in entities)

    grids = [e for e in entities if e["kind"] == "TimberGrid"]
    x_ids = [line["id"] for line in grids[0]["x_lines"]] if grids else []
    y_ids = [line["id"] for line in grids[0]["y_lines"]] if grids else []
    level_index = {e["id"]: e["index"] for e in entities if e["kind"] == "Level"}
    walls = [e for e in entities if e["kind"] == "Wall"]
    wall_key = {w["id"]: w["generation_key"] for w in walls}

    summary = {
        "counts": dict(sorted(counts.items())),
        "walls": [
            {
                "wall_id": w["id"],
                "generation_key": w["generation_key"],
                "level_id": w["level_id"],
                "level_index": level_index.get(w["level_id"]),
                "elevation_side": elevation_side(w["generation_key"], x_ids, y_ids),
            }
            for w in walls
        ],
        "openings": [
            {
                "opening_id": o["id"],
                "wall_key": wall_key.get(o["wall_id"]),
                "opening_kind": o["opening_kind"],
                "width_m": o["width_m"],
                "height_m": o["height_m"],
                "sill_height_m": o["sill_height_m"],
                "offset_m": o["offset_m"],
            }
            for o in entities
            if o["kind"] == "Opening"
        ],
        "ranges": [dict(r) for r in RANGES],
    }
    project = {"building": value["building"], "records": authored}
    return EngineContext(catalogs=catalogs(), project=project, summary=summary)
