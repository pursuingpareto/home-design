"""The `structural_checks` selector (ANL-001 §11.3; D056, D061: exactly what the builder reads).

From the snapshot, no upstream artifact: the frame's rule and mode; the roof's ridge axis, pitch, and
overhang; per member except sills its axis, section size, and material's species, grade, and density; per sill
only what its "Not checked" row prints (ID, key, role); the number of connections (all "not checked"); per
wall on Level 1 and above its line, height, and layers' thicknesses and materials (not their functions: every layer
weighs by its own material, the framing layer's being its fill), and its framing's volume per material;
its key names it (not its ID). Not selected: Level 0 walls and their pieces, openings (walls weigh by gross area), connections'
contents, levels and the footprint (the members' axes carry them), frame parameters, and the `WallSystem`.
"""

from __future__ import annotations

import math
from typing import Any

from homedesign.model.schema import Snapshot


def _utf16(text: str) -> bytes:
    return text.encode("utf-16-be")


def _material(record: Any) -> dict[str, Any]:
    return {"name": record.name, "species": record.species, "density_kg_m3": record.density_kg_m3}


def select_structural_checks(snapshot: Snapshot) -> dict[str, Any]:
    by_id: dict[str, Any] = {e.id: e for e in snapshot.entities}
    building = snapshot.building
    frame = by_id[building.frame_system_id]
    grid = by_id[frame.grid_id]
    roof = by_id[building.roof_id]
    members, sills = [], []
    for m in sorted((e for e in snapshot.entities if e.kind == "TimberMember"), key=lambda e: _utf16(e.generation_key)):
        if m.member_role == "SILL":
            sills.append({"id": m.id, "generation_key": m.generation_key, "role": m.member_role})
            continue
        section, material = by_id[m.section_id], by_id[m.material_id]
        members.append({
            "id": m.id, "generation_key": m.generation_key, "role": m.member_role, "start_m": list(m.start_m), "end_m": list(m.end_m),
            "actual_width_m": section.actual_width_m, "actual_depth_m": section.actual_depth_m,
            "species": material.species, "grade": material.grade, "density_kg_m3": material.density_kg_m3,
        })
    walls = []
    upper_levels = {e.id for e in snapshot.entities if e.kind == "Level" and e.index >= 1}
    for wall in sorted((e for e in snapshot.entities if e.kind == "Wall" and e.level_id in upper_levels), key=lambda e: _utf16(e.generation_key)):
        definition = by_id[wall.assembly_definition_id]
        # The builder weighs the framing by its volume per material, so that is what it reads (D061: after the projection
        # it applies), summed here in the pieces' order: moving an opening, or trading one cripple's length for another's,
        # changes nothing the checks read unless a volume changes.
        framing: dict[tuple, dict[str, Any]] = {}
        for piece_id in wall.framing_ids:  # ascending generation_key
            piece = by_id[piece_id]
            section = by_id[piece.section_id]
            material = _material(by_id[piece.material_id])
            key = (material["name"], material["species"], material["density_kg_m3"])
            entry = framing.setdefault(key, {**material, "volume_m3": 0.0})
            entry["volume_m3"] += section.actual_width_m * section.actual_depth_m * math.dist(piece.start_m, piece.end_m)
        walls.append({
            "generation_key": wall.generation_key, "start_m": list(wall.start_m), "end_m": list(wall.end_m),
            "height_m": wall.height_m,
            "layers": [{"thickness_m": layer.thickness_m, **_material(by_id[layer.material_id])}
                       for layer in definition.layers],
            "framing": list(framing.values()),
        })
    return {
        "frame": {"generation_rule_version": grid.generation_rule_version, "generation_mode": frame.generation_mode},
        "roof": {"ridge_axis": roof.ridge_axis, "pitch_rad": roof.pitch_rad, "eave_overhang_m": roof.eave_overhang_m},
        "members": members,
        "sills": sills,
        "connection_count": sum(1 for e in snapshot.entities if e.kind == "Connection"),
        "walls": walls,
    }
