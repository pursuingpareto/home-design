"""The price tables, real and test (EST-002 §6; D135, D142, D163, D164).

Small, versioned JSON files in ``estimating/data``, as ANL-001's tables in ``analysis/data``. A table's ``version``
identifies its rows exactly (any change to a row is a new version), so the estimate's fingerprint holds only the
table's ``table``, ``version``, and ``test_values`` (§12.4); the rows reach the builder as context.

Money is USD cents per unit of the key family (``UNIT_BY_FAMILY``), integers, ``low_minor <= high_minor``; a point
price is a range of zero width. Contingency is in basis points (1000 = 10%). Rows are keyed by the estimate's line
keys exactly: a key the table lacks is "Missing information", with no fallback by family or section (§6.1).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any

from .pricebook import UNIT_BY_FAMILY

DATA = Path(__file__).parent / "data"
REAL, TEST = "real", "test"
FILES = {REAL: "prices", TEST: "test-prices"}
ALLOWANCE_CATEGORIES = ("subcontractors", "site_work", "permits")
MAX_BP = 10000  # 100% (§7.3)
SAFE = 2**53 - 1


@dataclass(frozen=True)
class PriceTable:
    table: str
    version: str
    test_values: bool
    currency: str
    region: str
    source: str
    as_of: str
    rows: dict[str, dict[str, Any]]  # by line key
    allowances: dict[str, dict[str, Any]]  # by category
    contingency: dict[str, Any] | None

    def identity(self) -> dict[str, Any]:
        """What the estimate's fingerprint holds of the table (§12.4)."""
        return {"table": self.table, "version": self.version, "test_values": self.test_values}

    def info(self) -> dict[str, Any]:
        """What the payload states of the table (§12.2; the region beside the prices, D163)."""
        return {**self.identity(), "region": self.region, "source": self.source, "as_of": self.as_of}


def _date(value: Any) -> bool:
    if not isinstance(value, str) or len(value) != 10:
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _text(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _money(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= SAFE


def _range_problems(where: str, value: Any, low: str, high: str, limit: int = SAFE) -> list[str]:
    if not isinstance(value, dict) or not {low, high} <= set(value):
        return [f"{where}: needs {low} and {high}"]
    if not (_money(value[low]) and _money(value[high])) or value[high] > limit:
        return [f"{where}: {low} and {high} must be integers from 0 to {limit}"]
    if value[low] > value[high]:
        return [f"{where}: {low} is above {high}"]
    return []


def _cited(where: str, entry: dict[str, Any]) -> list[str]:
    problems = []
    if not _text(entry.get("source")):
        problems.append(f"{where}: no source")
    if not _date(entry.get("as_of")):
        problems.append(f"{where}: as_of must be a date (YYYY-MM-DD)")
    if not _text(entry.get("region")):
        problems.append(f"{where}: no region")
    return problems


ROW_FIELDS = {"key", "unit", "material", "labor", "source", "as_of", "region", "basis", "note"}
TABLE_FIELDS = {"table", "version", "test_values", "currency", "region", "source", "as_of", "note", "rows", "allowances", "contingency"}
CITED_FIELDS = {"source", "as_of", "region", "basis", "note"}


def table_problems(data: Any) -> list[str]:
    """Every way ``data`` fails §6.1's form: units by family, ``low <= high``, cited rows, no duplicate keys."""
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
    if data.get("currency") != "USD":
        problems.append("currency must be USD")
    seen: set[str] = set()
    for k, row in enumerate(data.get("rows", None) if isinstance(data.get("rows"), list) else []):
        where = f"rows[{k}]"
        if not isinstance(row, dict):
            problems.append(f"{where}: not an object")
            continue
        problems += [f"{where}: unknown field {f!r}" for f in sorted(set(row) - ROW_FIELDS)]
        key = row.get("key")
        if not _text(key):
            problems.append(f"{where}: no key")
            continue
        if key in seen:
            problems.append(f"{where}: duplicate key {key!r}")
        seen.add(key)
        family = next((u for prefix, u in UNIT_BY_FAMILY.items() if key.startswith(prefix)), None)
        if family is None:
            problems.append(f"{where}: {key!r} is no line key family")
        elif row.get("unit") != family:
            problems.append(f"{where}: {key!r} needs unit {family!r}")
        if "material" not in row and "labor" not in row:
            problems.append(f"{where}: gives neither material nor labor")
        if "material" in row:
            problems += _range_problems(f"{where}.material", row["material"], "low_minor", "high_minor")
        if "labor" in row and row["labor"] != "included":
            problems += _range_problems(f"{where}.labor", row["labor"], "low_minor", "high_minor")
        problems += _cited(where, row)
    if not isinstance(data.get("rows"), list):
        problems.append("rows must be a list")
    allowances = data.get("allowances", [])
    if not isinstance(allowances, list):
        problems.append("allowances must be a list")
        allowances = []
    categories: set[str] = set()
    for k, entry in enumerate(allowances):
        where = f"allowances[{k}]"
        if not isinstance(entry, dict) or entry.get("category") not in ALLOWANCE_CATEGORIES:
            problems.append(f"{where}: category must be one of {', '.join(ALLOWANCE_CATEGORIES)}")
            continue
        if entry["category"] in categories:
            problems.append(f"{where}: duplicate category {entry['category']!r}")
        categories.add(entry["category"])
        problems += [f"{where}: unknown field {f!r}" for f in sorted(set(entry) - CITED_FIELDS - {"category", "low_minor", "high_minor"})]
        problems += _range_problems(where, entry, "low_minor", "high_minor")
        problems += _cited(where, entry)
    contingency = data.get("contingency")
    if contingency is not None:
        if not isinstance(contingency, dict):
            problems.append("contingency must be an object or null")
        else:
            problems += [f"contingency: unknown field {f!r}" for f in sorted(set(contingency) - CITED_FIELDS - {"low_bp", "high_bp"})]
            problems += _range_problems("contingency", contingency, "low_bp", "high_bp", MAX_BP)
            problems += _cited("contingency", contingency)
    return problems


def table_from(data: dict[str, Any]) -> PriceTable:
    problems = table_problems(data)
    if problems:
        raise ValueError(f"price table {data.get('table')!r} is invalid: " + "; ".join(problems))
    return PriceTable(
        table=data["table"], version=data["version"], test_values=data["test_values"], currency=data["currency"],
        region=data["region"], source=data["source"], as_of=data["as_of"],
        rows={row["key"]: row for row in data["rows"]},
        allowances={entry["category"]: entry for entry in data.get("allowances", [])},
        contingency=data.get("contingency"),
    )


def read_table_file(name: str) -> dict[str, Any]:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


@cache
def price_table(which: str) -> PriceTable:
    """The table ``HOMEDESIGN_ESTIMATING_TABLES`` names (§6.4)."""
    if which not in FILES:
        raise ValueError(f"unknown price table {which!r}")
    return table_from(read_table_file(FILES[which]))
