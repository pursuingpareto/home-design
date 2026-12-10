"""The carbon tables, real and test (ENV-001 §6; D135, D137, D142, D168).

JSON files beside the price tables in ``estimating/data``, selected by the same setting (``HOMEDESIGN_ESTIMATING_TABLES``):
``real`` reads ``carbon.json``, ``test`` reads ``test-carbon.json``. A table's ``version`` identifies its rows exactly,
so ``embodied_carbon``'s fingerprint holds only ``table``, ``version``, and ``test_values`` (§12.4).

A material row is keyed by the model's material **name** exactly and is per ``m3``, or per ``kg`` with
``density_kg_m3`` (an integer above 0) in the same row; a connection row is keyed by connection type and is per
``each``. Factors are integer grams CO2e per unit, ``low_g <= high_g``: ``fossil`` (A1–A3 emissions) and
``biogenic`` (carbon stored in the material, as a positive amount). A row may give either part or both; a part it
omits is missing, never 0. Every row cites its source, the date it was read, and its region (§6.1).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import Any

from homedesign.model.connections import CONNECTION_TYPES

from .tables import REAL, TEST, SAFE, _cited, _date, _range_problems, _text, read_table_file

CARBON_FILES = {REAL: "carbon", TEST: "test-carbon"}

PARTS = ("fossil", "biogenic")
TABLE_FIELDS = {"table", "version", "test_values", "boundary", "region", "source", "as_of", "note", "materials", "connections"}
CITED_FIELDS = {"source", "as_of", "region", "basis", "note"}
MATERIAL_FIELDS = {"material", "unit", "density_kg_m3", *PARTS, *CITED_FIELDS}
CONNECTION_FIELDS = {"connection_type", "unit", *PARTS, *CITED_FIELDS}


@dataclass(frozen=True)
class CarbonTable:
    table: str
    version: str
    test_values: bool
    region: str
    source: str
    as_of: str
    materials: dict[str, dict[str, Any]]  # by material name
    connections: dict[str, dict[str, Any]]  # by connection type

    def identity(self) -> dict[str, Any]:
        """What `embodied_carbon`'s fingerprint holds of the table (§12.4)."""
        return {"table": self.table, "version": self.version, "test_values": self.test_values}

    def info(self) -> dict[str, Any]:
        """What the payload states of the table (§12.2; one stated region, §11)."""
        return {**self.identity(), "region": self.region, "source": self.source, "as_of": self.as_of}


def _row_problems(where: str, row: dict[str, Any], allowed: set[str]) -> list[str]:
    problems = [f"{where}: unknown field {f!r}" for f in sorted(set(row) - allowed)]
    if not any(part in row for part in PARTS):
        problems.append(f"{where}: gives neither fossil nor biogenic")
    for part in PARTS:
        if part in row:
            problems += _range_problems(f"{where}.{part}", row[part], "low_g", "high_g")
    if "basis" in row and not _text(row["basis"]):
        problems.append(f"{where}: basis must be text")
    return problems + _cited(where, row)


def carbon_table_problems(data: Any) -> list[str]:
    """Every way ``data`` fails §6.1's form: units by key family, a density with every ``kg`` row, ``low <= high``,
    cited rows, no duplicate keys, ``boundary`` A1-A3."""
    if not isinstance(data, dict):
        return ["the table is not an object"]
    problems = [f"unknown field {k!r}" for k in sorted(set(data) - TABLE_FIELDS)]
    for field in ("table", "version", "region", "source"):
        if not _text(data.get(field)):
            problems.append(f"{field}: missing")
    if not _date(data.get("as_of")):
        problems.append("as_of must be a date (YYYY-MM-DD)")
    if not isinstance(data.get("test_values"), bool):
        problems.append("test_values must be true or false")
    if data.get("boundary") != "A1-A3":
        problems.append("boundary must be A1-A3")
    materials, connections = data.get("materials"), data.get("connections")
    if not isinstance(materials, list):
        problems.append("materials must be a list")
        materials = []
    if not isinstance(connections, list):
        problems.append("connections must be a list")
        connections = []
    seen: set[str] = set()
    for k, row in enumerate(materials):
        where = f"materials[{k}]"
        if not isinstance(row, dict):
            problems.append(f"{where}: not an object")
            continue
        name = row.get("material")
        if not _text(name):
            problems.append(f"{where}: no material")
            continue
        if name in seen:
            problems.append(f"{where}: duplicate material {name!r}")
        seen.add(name)
        unit, density = row.get("unit"), row.get("density_kg_m3")
        if unit == "kg":
            if not (isinstance(density, int) and not isinstance(density, bool) and 0 < density <= SAFE):
                problems.append(f"{where}: a kg row needs density_kg_m3, an integer above 0")
        elif unit == "m3":
            if "density_kg_m3" in row:
                problems.append(f"{where}: density_kg_m3 is only for a kg row")
        else:
            problems.append(f"{where}: unit must be m3 or kg")
        problems += _row_problems(where, row, MATERIAL_FIELDS)
    types: set[str] = set()
    for k, row in enumerate(connections):
        where = f"connections[{k}]"
        if not isinstance(row, dict):
            problems.append(f"{where}: not an object")
            continue
        type_ = row.get("connection_type")
        if type_ not in CONNECTION_TYPES:
            problems.append(f"{where}: connection_type must be one of {', '.join(CONNECTION_TYPES)}")
            continue
        if type_ in types:
            problems.append(f"{where}: duplicate connection type {type_!r}")
        types.add(type_)
        if row.get("unit") != "each":
            problems.append(f"{where}: a connection row needs unit 'each'")
        problems += _row_problems(where, row, CONNECTION_FIELDS)
    return problems


def carbon_table_from(data: dict[str, Any]) -> CarbonTable:
    problems = carbon_table_problems(data)
    if problems:
        raise ValueError(f"carbon table {data.get('table')!r} is invalid: " + "; ".join(problems))
    return CarbonTable(
        table=data["table"], version=data["version"], test_values=data["test_values"], region=data["region"],
        source=data["source"], as_of=data["as_of"],
        materials={row["material"]: row for row in data["materials"]},
        connections={row["connection_type"]: row for row in data["connections"]},
    )


@cache
def carbon_table(which: str) -> CarbonTable:
    """The carbon table ``HOMEDESIGN_ESTIMATING_TABLES`` names (§6.4)."""
    if which not in CARBON_FILES:
        raise ValueError(f"unknown carbon table {which!r}")
    return carbon_table_from(read_table_file(CARBON_FILES[which]))
