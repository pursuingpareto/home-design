"""The scripted engine: deterministic and offline (D095; AI-001 §7.1).

It maps a request text, compared after trimming and Unicode case folding, to a fixed list of replies:
the first for the first attempt, the next for each repair. The table is written for Reference House
001 v3. A project's record IDs are minted per project (D041), so each reply names records through the
request's context (by generation key, label, or position), never by a literal ID.

Where it runs: every test, CI, the e2e tests, and local development without a key. It is selected by
configuration only (``HOMEDESIGN_AI_ENGINE=scripted``), never by default.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .engine import EngineContext, EngineIdentity, EngineReply, EngineRequest

SCRIPTED = EngineIdentity("scripted", "scripted-1")  # the version changes when the script changes
UNKNOWN_REASON = "The scripted engine has no answer for this request."

FT = 0.3048

Reply = Callable[[EngineContext], EngineReply]


def normalize(text: str) -> str:
    return text.strip().casefold()


# --- reading the context ------------------------------------------------------------------------------


def _records(ctx: EngineContext, kind: str) -> list[dict[str, Any]]:
    return [r for r in ctx.project["records"] if r["kind"] == kind]


def _windows(ctx: EngineContext) -> list[dict[str, Any]]:
    return [o for o in ctx.summary["openings"] if o["opening_kind"] == "WINDOW"]


def _wall_id(ctx: EngineContext, key: str) -> str:
    return next(w["wall_id"] for w in ctx.summary["walls"] if w["generation_key"] == key)


def _depth(ctx: EngineContext) -> float:
    return _records(ctx, "Footprint")[0]["depth_m"]


def _set_opening(opening: dict[str, Any], **change: float) -> dict[str, Any]:
    args = {"opening_id": opening["opening_id"]} | {k: opening[k] for k in ("width_m", "height_m", "sill_height_m", "offset_m")}
    return {"type": "SetOpening", "args": args | change}


def _width(ctx: EngineContext, width_m: float) -> dict[str, Any]:
    return {"type": "SetFootprintDimensions", "args": {"width_m": width_m, "depth_m": _depth(ctx)}}


def _reply(explanation: str, steps: list[dict[str, Any]], unsupported: str | None = None) -> EngineReply:
    return EngineReply(explanation=explanation, steps=steps, unsupported=unsupported, no_change_reason=None)


def _no_change(explanation: str, reason: str) -> EngineReply:
    return EngineReply(explanation=explanation, steps=[], unsupported=None, no_change_reason=reason)


# --- the script (§7.1) ----------------------------------------------------------------------------------


def _move_first_window(ctx: EngineContext) -> EngineReply:
    first = _windows(ctx)[0]
    return _reply("Moves the first window 10 cm along its wall.", [_set_opening(first, offset_m=first["offset_m"] + 0.1)])


def _stud_infill_40ft(ctx: EngineContext) -> EngineReply:
    stud = next(d for d in _records(ctx, "AssemblyDefinition") if d["label"] == "stud-infill")
    return _reply(
        "Switches every wall to the stud-infill assembly and sets the footprint to 40'-0\" wide.",
        [{"type": "SetWallAssembly", "args": {"assembly_definition_id": stud["id"]}}, _width(ctx, 40 * FT)],
    )


def _remove_windows(ctx: EngineContext) -> EngineReply:
    windows = _windows(ctx)
    return _reply(f"Removes all {len(windows)} windows.", [{"type": "RemoveOpening", "args": {"opening_id": o["opening_id"]}} for o in windows])


def _posts_10x10(ctx: EngineContext) -> EngineReply:
    return _reply(
        "Adds a 10x10 section and uses it for every post.",
        [
            {"type": "AddSection", "args": {"nominal_label": "10x10", "actual_width_m": 0.2413, "actual_depth_m": 0.2413}},
            {"type": "SetMemberSection", "args": {"role": "POST", "section_id": {"created_by_step": 0}}},
        ],
    )


def _width_90ft(ctx: EngineContext) -> EngineReply:
    return _reply("Sets the footprint to 90'-0\" wide.", [_width(ctx, 90 * FT)])


def _width_allowed(ctx: EngineContext) -> EngineReply:
    # D108: 72'-0" (three 24'-0" bays) is the widest the current grid allows; 80'-0" would make 26'-8" bays.
    return _reply("Sets the footprint to 72'-0\" wide, the widest the current three-bay grid allows.", [_width(ctx, 72 * FT)])


def _window_and_bathroom(ctx: EngineContext) -> EngineReply:
    wall = _wall_id(ctx, "wall/axis-y/x3/y1-y2/level-1")
    window = {"wall_id": wall, "opening_kind": "WINDOW", "width_m": 1 * FT, "height_m": 1 * FT, "sill_height_m": 6 * FT, "offset_m": 9 * FT}
    return _reply("Adds a small window to the upper east wall.", [{"type": "AddOpening", "args": window}], unsupported="a bathroom")


def _bathroom(ctx: EngineContext) -> EngineReply:
    return _no_change("Rooms are not part of the model yet.", "Rooms are not part of the model yet, so a bathroom cannot be added.")


def _move_and_back(ctx: EngineContext) -> EngineReply:
    first = _windows(ctx)[0]
    return _reply(
        "Moves the first window 10 cm and then back.",
        [_set_opening(first, offset_m=first["offset_m"] + 0.1), _set_opening(first)],
    )


def _strong_enough(ctx: EngineContext) -> EngineReply:
    return _no_change(
        "Structural adequacy is not assessed here.",
        "No structural claim can be made: the framing is preliminary and has not been checked by a qualified professional, so nothing was changed.",
    )


# Request (as normalized) -> replies, one per attempt. TEST-004 and UI-005 may add rows (vs-03.md §17).
SCRIPT: dict[str, tuple[Reply, ...]] = {
    "move the first window 10 cm": (_move_first_window,),
    "switch to stud infill and make it 40 feet wide": (_stud_infill_40ft,),
    "remove every window": (_remove_windows,),
    "use 10x10 posts": (_posts_10x10,),
    "make it 90 feet wide": (_width_90ft, _width_90ft, _width_90ft),
    "make it 90 feet wide, or as wide as allowed": (_width_90ft, _width_allowed),
    "add a window and a bathroom": (_window_and_bathroom,),
    "add a bathroom": (_bathroom,),
    "move the first window and move it back": (_move_and_back,),
    "is the frame strong enough?": (_strong_enough,),
}


class ScriptedEngine:
    identity = SCRIPTED

    def __init__(self, script: dict[str, tuple[Reply, ...]] | None = None) -> None:
        self.script = SCRIPT if script is None else script

    def propose(self, request: EngineRequest, *, deadline: float) -> EngineReply:
        replies = self.script.get(normalize(request.request_text))
        if not replies:
            return _no_change("", UNKNOWN_REASON)
        # The last reply repeats if the script runs out of replies for the repairs.
        return replies[min(len(request.attempts), len(replies) - 1)](request.context)
