"""`preliminary_estimate` payload, builder, and money rounding (artifacts.md §8; EST-001 §4; ART-002 §7; ART-003 §7; EST-002).

The lines are EST-001's, ART-002's, and ART-003's: one per timber aggregate (per meter of reference-axis length), per
connection type in use (each, D054), per assembly layer in use (per square meter, D082), and per wall framing kind and
section (per meter, D070). Version 4 (EST-002) prices each line's **material** and **labor** as low–high ranges from
the owner's overrides, else the price table, else "Missing information" (§7.1); adds the three allowances (§8), a
contingency on the subtotal (§9), FR-08's six categories with gating and no partial sum (§10; D161), the missing
list, and the scope label (§11). Every amount uses one exact rounding rule, rounded once, half-even.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from homedesign.dependencies.registry import Derivation, DerivationContext, Outcome
from homedesign.model.connections import ConnectionType
from homedesign.model.schema import LayerFunction, MemberRole, PieceKind, SafeInt, Uuid
from homedesign.timber.schedule import Assumption

from .pricebook import is_legacy
from .tables import ALLOWANCE_CATEGORIES, PriceTable

GENERATOR_ID, GENERATOR_VERSION = "estimate-vs01", "4"
COST_INPUTS_MISSING = {"code": "COST_INPUTS_MISSING", "message": "Some prices or categories are missing information; no total is reported."}
TEST_VALUES = {"code": "TEST_VALUES", "message": "Test values, not real data: these prices say nothing about a real building's cost."}
SCOPE_LABEL = "Frame and walls only: not the cost of a whole house"
NOT_INCLUDED = ("foundation", "roofing", "floors (decking and finishes)", "windows and doors", "plumbing", "electrical", "heating", "finishes")
CATEGORIES = ("materials", "labor", "subcontractors", "site_work", "permits", "contingency")  # FR-08's order
# D159: each allowance covers the frame and walls only, in plain words.
DESCRIPTIONS = {
    "subcontractors": "Trade work on the frame and walls quoted as a lump sum rather than per line (for example a plastering crew's quote), not already in a line's labor.",
    "site_work": "What raising the frame and building the walls needs on site: delivery, crane and raising equipment, staging, and weather protection for the frame and the bales.",
    "permits": "Permit and inspection fees and professional fees for the frame and walls, such as an engineer's review of the frame.",
}
CATEGORY_NAMES = {"subcontractors": "Subcontractors", "site_work": "Site work", "permits": "Permits and fees"}


class _Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False, frozen=True, populate_by_name=True, serialize_by_alias=True)


From = Literal["override", "table"]


class Scope(_Strict):
    label: Literal["Frame and walls only: not the cost of a whole house"]
    not_included: list[str]


class PriceTableInfo(_Strict):
    table: str
    version: str
    test_values: bool
    region: str
    source: str
    as_of: str


class PriceBookInfo(_Strict):
    price_book_id: Uuid
    price_book_version: int
    format: Literal[1, 2]  # 1: a VS-01 book as stored, read as material prices (D162)
    as_of: str
    source: str
    geography: str


class Part(_Strict):
    """A line's material or labor (§7.1): ``priced`` with its unit and amount ranges; ``included`` (labor in the
    material price); ``excluded`` (labor, D160, with the reason); or ``missing`` (every other field null, never 0)."""

    status: Literal["priced", "included", "excluded", "missing"]
    from_: From | None = Field(alias="from")
    unit_low_minor: SafeInt | None
    unit_high_minor: SafeInt | None
    low_minor: SafeInt | None
    high_minor: SafeInt | None
    source: str | None
    as_of: str | None
    region: str | None
    reason: str | None


class _Line(_Strict):
    key: str
    material: Part
    labor: Part
    priced: bool  # material priced, and labor priced, included, or excluded (§7.2)


class TimberLine(_Line):
    kind: Literal["timber"]
    role: MemberRole
    nominal_section: str
    quantity_value: float
    quantity_unit: Literal["m"]


class ConnectionLine(_Line):
    kind: Literal["connection"]
    connection_type: ConnectionType
    quantity_value: Annotated[SafeInt, Field(ge=1)]
    quantity_unit: Literal["each"]


class AssemblyLine(_Line):
    """One line per definition and layer in use, the framing layer's fill included (D070, D082; ART-003 §7.1)."""

    kind: Literal["assembly"]
    assembly_label: str
    layer: str
    layer_function: LayerFunction
    material_name: str
    quantity_value: float
    quantity_unit: Literal["m2"]


class WallFramingLine(_Line):
    """One line per wall framing kind and section in use, priced per meter, with its count beside (D070)."""

    kind: Literal["wallframing"]
    piece_kind: PieceKind
    nominal_section: str
    count: Annotated[SafeInt, Field(ge=1)]
    quantity_value: float
    quantity_unit: Literal["m"]


LineItem = Annotated[TimberLine | ConnectionLine | AssemblyLine | WallFramingLine, Field(discriminator="kind")]


class Category(_Strict):
    """One of FR-08's six (§10.1): ``priced`` (low and high), ``excluded`` (with the reason), or ``missing``.

    Allowances carry D159's description and, when priced, where the range came from; the contingency carries its
    rate in basis points whenever it is known, even when missing for want of a complete subtotal (§9)."""

    category: Literal["materials", "labor", "subcontractors", "site_work", "permits", "contingency"]
    status: Literal["priced", "excluded", "missing"]
    low_minor: SafeInt | None
    high_minor: SafeInt | None
    reason: str | None
    description: str | None
    from_: From | None = Field(alias="from")
    source: str | None
    as_of: str | None
    region: str | None
    low_bp: SafeInt | None
    high_bp: SafeInt | None


class Range(_Strict):
    low_minor: SafeInt
    high_minor: SafeInt


class MissingItem(_Strict):
    """One missing item, for ALT-001's data readiness list and the browser's words (§10.3)."""

    category: Literal["materials", "labor", "subcontractors", "site_work", "permits", "contingency"]
    key: str | None
    part: Literal["material", "labor"] | None
    text: str


class PreliminaryEstimatePayload(_Strict):
    model_config = ConfigDict(title="preliminary_estimate payload (artifacts.md §8)")

    scope: Scope
    coverage: Literal["none", "partial", "complete"]
    currency: Literal["USD"]
    price_table: PriceTableInfo
    price_book: PriceBookInfo | None
    line_items: list[LineItem]
    categories: list[Category]  # FR-08's order, always six
    totals: Range | None  # only when complete (D136, D161): never a partial sum
    missing: list[MissingItem]
    assumptions: list[Assumption]  # FRAME_AND_WALLS_ONLY, then the timber schedule's, then the assembly schedule's


def amount_minor(unit_price_minor: int, quantity: float | int) -> int:
    """Exact product of an integer price and a double's exact binary value (or an integer count), rounded half-even."""
    exact = Decimal(unit_price_minor) * Decimal(quantity)  # Decimal(float) is exact
    return int(exact.to_integral_value(rounding=ROUND_HALF_EVEN))


def percent_minor(amount: int, basis_points: int) -> int:
    """``amount × basis_points / 10000``, exact in integers and rounded once, half-even (§9)."""
    quotient, remainder = divmod(amount * basis_points, 10000)
    if remainder * 2 > 10000 or (remainder * 2 == 10000 and quotient % 2 == 1):
        quotient += 1
    return quotient


def _utf16(text: str) -> bytes:
    return text.encode("utf-16-be")


def _part(status: str, **fields: Any) -> dict[str, Any]:
    return {"status": status, "from": None, "unit_low_minor": None, "unit_high_minor": None, "low_minor": None, "high_minor": None,
            "source": None, "as_of": None, "region": None, "reason": None, **fields}


def _category(category: str, status: str, **fields: Any) -> dict[str, Any]:
    return {"category": category, "status": status, "low_minor": None, "high_minor": None, "reason": None,
            "description": DESCRIPTIONS.get(category), "from": None, "source": None, "as_of": None, "region": None,
            "low_bp": None, "high_bp": None, **fields}


# --- the overrides, as read (EST-002 §7.3; D162) ------------------------------------------------------------------


class _Overrides:
    """A stored book, format 2 or VS-01, read into per-key parts, allowances, contingency, and the labor exclusion."""

    def __init__(self, row: dict[str, Any] | None) -> None:
        self.info: dict[str, Any] | None = None
        self.rows: dict[str, dict[str, Any]] = {}
        self.allowances: dict[str, dict[str, Any]] = {}
        self.contingency: dict[str, Any] | None = None
        self.labor_excluded: str | None = None
        if row is None:
            return
        book = row["book"]
        legacy = is_legacy(book)
        self.info = {"price_book_id": row["price_book_id"], "price_book_version": row["version"], "format": 1 if legacy else 2,
                     "as_of": book["as_of"], "source": book["source"], "geography": book["geography"]}
        cited = {"source": book["source"], "as_of": book["as_of"], "region": book["geography"]}
        for r in book["rows"]:
            parts: dict[str, Any] = {}
            if legacy:  # D162: a material price of zero width, labor from the table
                parts["material"] = {"low_minor": r["unit_price_minor"], "high_minor": r["unit_price_minor"]}
            else:
                if r.get("material") is not None:
                    parts["material"] = r["material"]
                if r.get("labor") is not None:
                    parts["labor"] = r["labor"]
            source = r.get("source") or book["source"]
            as_of = r.get("as_of") or book["as_of"]
            self.rows[r["key"]] = {"parts": parts, "cite": {"source": source, "as_of": as_of, "region": book["geography"]}}
        if legacy:
            return
        for category in ALLOWANCE_CATEGORIES:
            entry = (book.get("allowances") or {}).get(category)
            if entry is not None:
                self.allowances[category] = {**entry, "cite": {**cited, "source": entry.get("source") or book["source"]}}
        if book.get("contingency") is not None:
            entry = book["contingency"]
            self.contingency = {**entry, "cite": {**cited, "source": entry.get("source") or book["source"]}}
        if book.get("labor_excluded") is not None:
            self.labor_excluded = book["labor_excluded"]["reason"]


# --- words for the missing list ---------------------------------------------------------------------------------

_CONNECTION_WORDS = {"PEGGED_MORTISE_TENON": "pegged mortise and tenon joints", "BRIDLE": "bridle joints", "HOUSED_DOVETAIL": "housed dovetail joints",
                     "STEEL_KNIFE_PLATE": "steel knife plates", "JOIST_HANGER": "joist hangers"}


def _words(line: dict[str, Any]) -> str:
    if line["kind"] == "timber":
        return f"{line['role'].lower().replace('_', ' ')}s {line['nominal_section']}"
    if line["kind"] == "connection":
        return _CONNECTION_WORDS.get(line["connection_type"], line["connection_type"].lower().replace("_", " "))
    if line["kind"] == "assembly":
        return f"{line['assembly_label']} wall {line['layer']}"
    return f"wall framing {line['piece_kind'].lower().replace('_', ' ')}s {line['nominal_section']}"


# --- the builder ------------------------------------------------------------------------------------------------


def _lines(schedule: dict[str, Any], assemblies: dict[str, Any]) -> list[dict[str, Any]]:
    """Today's lines (keys, quantities, kind-specific fields), in key order (EST-002 §5)."""
    lines = []
    for aggregate in schedule["aggregates"]:
        lines.append({"kind": "timber", "key": f"timber.{aggregate['role']}.{aggregate['nominal_section']}", "role": aggregate["role"],
                      "nominal_section": aggregate["nominal_section"], "quantity_value": aggregate["total_length_m"], "quantity_unit": "m"})
    per_type: dict[str, int] = {}
    for aggregate in schedule["connection_aggregates"]:  # one line per type in use (D054)
        per_type[aggregate["connection_type"]] = per_type.get(aggregate["connection_type"], 0) + aggregate["count"]
    for connection_type, count in per_type.items():
        lines.append({"kind": "connection", "key": f"connection.{connection_type}", "connection_type": connection_type,
                      "quantity_value": count, "quantity_unit": "each"})
    for aggregate in assemblies["layer_aggregates"]:  # the fill too (D082)
        lines.append({"kind": "assembly", "key": f"assembly.{aggregate['assembly_label']}.{aggregate['layer']}", "assembly_label": aggregate["assembly_label"],
                      "layer": aggregate["layer"], "layer_function": aggregate["function"], "material_name": aggregate["material_name"],
                      "quantity_value": aggregate["area_m2"], "quantity_unit": "m2"})
    for aggregate in assemblies["framing_aggregates"]:
        lines.append({"kind": "wallframing", "key": f"wallframing.{aggregate['piece_kind']}.{aggregate['nominal_section']}", "piece_kind": aggregate["piece_kind"],
                      "nominal_section": aggregate["nominal_section"], "count": aggregate["count"], "quantity_value": aggregate["total_length_m"], "quantity_unit": "m"})
    lines.sort(key=lambda line: _utf16(line["key"]))
    return lines


def _priced(unit: dict[str, int], quantity: float | int, origin: str, cite: dict[str, Any]) -> dict[str, Any]:
    return _part("priced", **{"from": origin}, unit_low_minor=unit["low_minor"], unit_high_minor=unit["high_minor"],
                 low_minor=amount_minor(unit["low_minor"], quantity), high_minor=amount_minor(unit["high_minor"], quantity), **cite)


def _table_cite(row: dict[str, Any]) -> dict[str, Any]:
    return {"source": row["source"], "as_of": row["as_of"], "region": row["region"]}


def _price_line(line: dict[str, Any], overrides: _Overrides, table: PriceTable) -> None:
    """§7.1: per part, the owner's override, then the table's row, then missing; labor may be included or excluded."""
    key, quantity = line["key"], line["quantity_value"]
    override = overrides.rows.get(key)
    row = table.rows.get(key)
    if override is not None and "material" in override["parts"]:
        line["material"] = _priced(override["parts"]["material"], quantity, "override", override["cite"])
    elif row is not None and "material" in row:
        line["material"] = _priced(row["material"], quantity, "table", _table_cite(row))
    else:
        line["material"] = _part("missing")
    if override is not None and "labor" in override["parts"]:  # a per-line labor override wins over the exclusion (D160)
        labor = override["parts"]["labor"]
        line["labor"] = _part("included", **{"from": "override"}, **override["cite"]) if labor == "included" else _priced(labor, quantity, "override", override["cite"])
    elif row is not None and row.get("labor") == "included":
        line["labor"] = _part("included", **{"from": "table"}, **_table_cite(row))
    elif overrides.labor_excluded is not None:
        line["labor"] = _part("excluded", reason=overrides.labor_excluded)
    elif row is not None and "labor" in row:
        line["labor"] = _priced(row["labor"], quantity, "table", _table_cite(row))
    else:
        line["labor"] = _part("missing")
    line["priced"] = line["material"]["status"] == "priced" and line["labor"]["status"] != "missing"


def _sum(parts: list[dict[str, Any]]) -> dict[str, int]:
    priced = [p for p in parts if p["status"] == "priced"]
    return {"low_minor": sum(p["low_minor"] for p in priced), "high_minor": sum(p["high_minor"] for p in priced)}


def build_estimate(
    schedule: dict[str, Any], assemblies: dict[str, Any], price_book: dict[str, Any] | None, table: PriceTable
) -> tuple[str, dict[str, Any], tuple[dict, ...]]:
    """(status, payload, warnings) from a CURRENT timber schedule's `aggregates`, `connection_aggregates`, and
    `assumptions`, a CURRENT assembly schedule's `layer_aggregates`, `framing_aggregates`, and `assumptions` (each
    its selection, or the whole payload), the project's stored book row (or None), and the price table."""
    overrides = _Overrides(price_book)
    lines = _lines(schedule, assemblies)
    for line in lines:
        _price_line(line, overrides, table)

    missing: list[dict[str, Any]] = []
    categories: dict[str, dict[str, Any]] = {}

    # Materials and labor (§10.1): the sum of their lines' parts, priced only when every line's part is.
    materials = [line["material"] for line in lines]
    for line in lines:
        if line["material"]["status"] == "missing":
            missing.append({"category": "materials", "key": line["key"], "part": "material", "text": f"Material price for {_words(line)}"})
    categories["materials"] = _category("materials", "priced", **_sum(materials)) if not any(p["status"] == "missing" for p in materials) else _category("materials", "missing")
    labor = [line["labor"] for line in lines]
    for line in lines:
        if line["labor"]["status"] == "missing":
            missing.append({"category": "labor", "key": line["key"], "part": "labor", "text": f"Labor price for {_words(line)}"})
    if any(p["status"] == "missing" for p in labor):
        categories["labor"] = _category("labor", "missing")
    elif overrides.labor_excluded is not None and not any(p["status"] == "priced" for p in labor):
        categories["labor"] = _category("labor", "excluded", reason=overrides.labor_excluded)
    else:  # with labor excluded, a line the owner hires out still counts (D160)
        categories["labor"] = _category("labor", "priced", **_sum(labor), reason=overrides.labor_excluded)

    # Allowances (§8): the owner's entry or exclusion, else the table's row, else missing.
    for category in ALLOWANCE_CATEGORIES:
        entry = overrides.allowances.get(category)
        row = table.allowances.get(category)
        if entry is not None and "excluded" in entry:
            categories[category] = _category(category, "excluded", reason=entry["excluded"])
        elif entry is not None:
            categories[category] = _category(category, "priced", low_minor=entry["low_minor"], high_minor=entry["high_minor"], **{"from": "override"}, **entry["cite"])
        elif row is not None:
            categories[category] = _category(category, "priced", low_minor=row["low_minor"], high_minor=row["high_minor"], **{"from": "table"}, **_table_cite(row))
        else:
            categories[category] = _category(category, "missing")
            missing.append({"category": category, "key": None, "part": None, "text": f"{CATEGORY_NAMES[category]}: enter an amount or mark it excluded"})

    # Contingency (§9): on the subtotal of the five others, only when that subtotal is complete.
    rate: dict[str, Any] | None = None
    if overrides.contingency is not None:
        rate = {"low_bp": overrides.contingency["low_bp"], "high_bp": overrides.contingency["high_bp"], "from": "override", **overrides.contingency["cite"]}
    elif table.contingency is not None:
        rate = {"low_bp": table.contingency["low_bp"], "high_bp": table.contingency["high_bp"], "from": "table", **_table_cite(table.contingency)}
    others = [categories[c] for c in CATEGORIES[:-1]]
    if rate is None:
        categories["contingency"] = _category("contingency", "missing")
        missing.append({"category": "contingency", "key": None, "part": None, "text": "Contingency: enter a percentage range"})
    elif any(c["status"] == "missing" for c in others):
        categories["contingency"] = _category("contingency", "missing", **rate)
        missing.append({"category": "contingency", "key": None, "part": None, "text": "Contingency: needs every other category priced or excluded"})
    else:
        subtotal = _sum(others)
        categories["contingency"] = _category("contingency", "priced", low_minor=percent_minor(subtotal["low_minor"], rate["low_bp"]),
                                              high_minor=percent_minor(subtotal["high_minor"], rate["high_bp"]), **rate)

    # Gating (§10.2).
    ordered = [categories[c] for c in CATEGORIES]
    anything = any(p["status"] == "priced" for line in lines for p in (line["material"], line["labor"])) or any(
        categories[c]["status"] == "priced" for c in ALLOWANCE_CATEGORIES)
    if not anything:
        coverage = "none"
    elif any(c["status"] == "missing" for c in ordered):
        coverage = "partial"
    else:
        coverage = "complete"
    payload = {
        "scope": {"label": SCOPE_LABEL, "not_included": list(NOT_INCLUDED)},
        "coverage": coverage,
        "currency": "USD",
        "price_table": table.info(),
        "price_book": overrides.info,
        "line_items": lines,
        "categories": ordered,
        "totals": _sum(ordered) if coverage == "complete" else None,  # the categories' sums, so they equal what is shown
        "missing": missing,
        "assumptions": [{"code": "FRAME_AND_WALLS_ONLY", "message": SCOPE_LABEL}, *(dict(a) for a in (*schedule["assumptions"], *assemblies["assumptions"]))],
    }
    warnings: list[dict] = []
    if coverage in ("none", "partial"):
        warnings.append(COST_INPUTS_MISSING)
    unused = sorted(set(overrides.rows) - {line["key"] for line in lines}, key=_utf16)
    if unused:
        warnings.append({"code": "PRICE_ROWS_UNUSED", "message": "Price book rows match no line item: " + ", ".join(unused) + "."})
    if table.test_values:
        warnings.append(TEST_VALUES)
    status = "UNAVAILABLE" if coverage == "none" else "CURRENT"
    return status, PreliminaryEstimatePayload.model_validate(payload).model_dump(mode="json", by_alias=True), tuple(warnings)


# What build_estimate reads of each schedule (DEP-001 §4.2; ART-003 §8.1).
SELECTED_LISTS = {
    "timber_schedule": ("aggregates", "connection_aggregates", "assumptions"),
    "assembly_schedule": ("layer_aggregates", "framing_aggregates", "assumptions"),
}


def select_estimate(upstream: Mapping[str, Outcome]) -> dict[str, Any]:
    """DEP-001 §4.2, ART-003 §8.1: each schedule's lists, or null when that schedule is not CURRENT.

    Not the schedules' fingerprints: re-identifying a grid line, or moving an opening along its wall,
    changes schedule rows but not these lists, and then the estimate's payload does not change either.
    """
    selection: dict[str, Any] = {}
    for kind, lists in SELECTED_LISTS.items():
        schedule = upstream.get(kind)
        if schedule is None or schedule.status != "CURRENT" or schedule.payload is None:
            selection[kind] = None
        else:
            selection[kind] = {key: _projected(key, schedule.payload[key]) for key in lists}
    return selection


# ENV-001 (D165) added `material_name` and `volume_m3` to these aggregates for `embodied_carbon`. The estimate does not read
# them, so it does not select them (D061): a volume that moves in its last bit must not stale an estimate that is unchanged.
_NOT_READ = {"aggregates": ("material_name", "volume_m3"), "framing_aggregates": ("material_name", "volume_m3")}


def _projected(key: str, rows: Any) -> Any:
    drop = _NOT_READ.get(key)
    return rows if drop is None else [{k: v for k, v in row.items() if k not in drop} for row in rows]


def external_inputs(row: dict[str, Any] | None, table: PriceTable) -> dict[str, Any]:
    """§12.4: the table's identity and the overrides' identity are fingerprinted; the rows are context only
    (``_table``, ``_book``), fully determined by them (a table version, or a book version, identifies its rows exactly)."""
    overrides = None if row is None else {"price_book_id": row["price_book_id"], "price_book_version": row["version"]}
    return {"price_table": table.identity(), "overrides": overrides, "_book": row, "_table": table}


def _derive(context: DerivationContext) -> Outcome:
    selection, external = context.selection, context.external
    status, payload, warnings = build_estimate(selection["timber_schedule"], selection["assembly_schedule"], external["_book"], external["_table"])
    return Outcome(status, payload, warnings)


def estimate_derivation(settings: Any = None) -> Derivation:
    """The estimate, reading the price table ``settings`` (an ``EstimatingSettings``) names; from the environment when
    none is given (``HOMEDESIGN_ESTIMATING_TABLES``, §6.4)."""
    from .settings import EstimatingSettings

    table = (settings or EstimatingSettings.from_env()).price_table()

    def _external(tx: Any, project_id: str) -> dict[str, Any]:
        return external_inputs(tx.get_price_book(project_id), table)

    return Derivation("preliminary_estimate", GENERATOR_ID, GENERATOR_VERSION, select_estimate, _derive,
                      depends_on=("timber_schedule", "assembly_schedule"), external_inputs=_external)
