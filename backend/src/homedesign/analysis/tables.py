"""The design-value and dead-load tables, real and test (ANL-001 §9; D132, D142, D154).

Small, versioned JSON files in ``analysis/data``. A table's ``version`` identifies its rows exactly (a changed
row is a new version), so the fingerprint holds only each table's ``table``, ``version``, and ``test_values``
(§11.4). Values are kept as published (psi, kg/m³, kPa or psf) and converted once to SI (§9.1).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from .units import psf_to_kpa, psi_to_kpa, exact

DATA = Path(__file__).parent / "data"

DIMENSION, BEAMS_AND_STRINGERS, POSTS_AND_TIMBERS = "dimension", "beams-and-stringers", "posts-and-timbers"
SIZE_CLASS_NAMES = {DIMENSION: "Dimension", BEAMS_AND_STRINGERS: "Beams and Stringers", POSTS_AND_TIMBERS: "Posts and Timbers"}
SPECIES_NAMES = {"eastern-white-pine": "eastern white pine", "spruce-pine-fir": "spruce-pine-fir"}
PROPERTIES = ("Fb", "Ft", "Fv", "Fc_perp", "Fc", "E", "Emin")


def species_name(species: str) -> str:
    return SPECIES_NAMES.get(species, species.replace("-", " "))


@dataclass(frozen=True)
class DesignValues:
    """One row, converted: stresses and moduli in kPa (kN/m²), as published in psi beside them."""

    index: int
    species: str
    size_class: str
    grade: str
    lowest: bool
    kpa: dict[str, float]
    psi: dict[str, Any]
    cf: dict[str, float] | None  # dimension lumber's size factors (Fb, Ft, Fc), from the row
    row: dict[str, Any]


@dataclass(frozen=True)
class Table:
    table: str
    version: str
    test_values: bool
    source: str
    rows: tuple[dict[str, Any], ...]

    def identity(self) -> dict[str, Any]:
        return {"table": self.table, "version": self.version, "test_values": self.test_values}


@dataclass(frozen=True)
class TableSet:
    """The two tables a run reads (``HOMEDESIGN_ANALYSIS_TABLES``)."""

    design_values: Table
    dead_loads: Table

    def identities(self) -> dict[str, Any]:
        return {"design_values": self.design_values.identity(), "dead_loads": self.dead_loads.identity()}

    @property
    def test_values(self) -> bool:
        return self.design_values.test_values or self.dead_loads.test_values

    # --- design values (§9.1) ------------------------------------------------------------------

    def design_rows(self, species: str, size_class: str) -> list[DesignValues]:
        out = []
        for i, row in enumerate(self.design_values.rows):
            if row["species"] == species and row["size_class"] == size_class:
                cf = None if row.get("CF") is None else {k: float(exact(row["CF"][k])) for k in ("Fb", "Ft", "Fc")}
                out.append(DesignValues(i, species, size_class, row["grade"], bool(row.get("lowest")),
                                        {k: psi_to_kpa(row[k]["psi"]) for k in PROPERTIES}, {k: row[k]["psi"] for k in PROPERTIES}, cf, row))
        return out

    # --- dead loads (§9.2) ---------------------------------------------------------------------

    def density(self, species: str | None, name: str) -> tuple[float, dict[str, Any]] | None:
        """kg/m³ and its row: timber by species, other materials by name; ``None`` without a row."""
        key = {"species": species} if species else {"name": name}
        for row in self.dead_loads.rows:
            if row.get("material") == key:
                return float(exact(row["density"]["kg_m3"])), row
        return None

    def buildup(self, which: str) -> tuple[float, dict[str, Any]] | None:
        """kPa (per sloped area for the roof, per floor area for the floor) and its row; ``None`` without one."""
        for row in self.dead_loads.rows:
            if row.get("buildup") == which:
                load = row["load"]
                value = float(exact(load["kPa"])) if "kPa" in load else psf_to_kpa(load["psf"])
                return value, row
        return None


@cache
def _load(name: str) -> Table:
    data = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
    return Table(data["table"], data["version"], data["test_values"], data["source"], tuple(data["rows"]))


REAL, TEST = "real", "test"


def table_set(which: str) -> TableSet:
    if which == REAL:
        return TableSet(_load("design-values"), _load("dead-loads"))
    if which == TEST:
        return TableSet(_load("test-design-values"), _load("test-dead-loads"))
    raise ValueError(f"unknown table set {which!r}")
