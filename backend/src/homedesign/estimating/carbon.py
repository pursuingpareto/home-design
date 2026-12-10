"""`embodied_carbon` payload, selector, and builder (artifacts.md §8B; ENV-001; D137, D165–D168).

Embodied carbon of the frame and walls, product stage A1–A3 (cradle to gate), as low–high ranges in whole kilograms
CO2e. The lines are the estimate's keys (D166), each naming its material, with its volume from the schedules (D165)
or its count of a connection type; beside them a summary per material and per connection type. Each part of a line
(``fossil``, the A1–A3 emissions, and ``stored``, the biogenic carbon in straw and timber) comes from the owner's
carbon book, else the carbon table, else is missing (§7.2). Stored carbon is reported beside the total and never
subtracted, added, or netted (D137): the payload has no net figure. Totals are given only when every line's part is
known (§10; D161's reasoning): no partial sum, and unknown is never 0 (D075).
"""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from homedesign.dependencies.registry import Derivation, DerivationContext, Outcome
from homedesign.model.connections import ConnectionType
from homedesign.model.schema import LayerFunction, MemberRole, PieceKind, SafeInt, Uuid
from homedesign.timber.schedule import Assumption

from .carbon_tables import CarbonTable
from .estimate import _CONNECTION_WORDS, NOT_INCLUDED

GENERATOR_ID, GENERATOR_VERSION = "carbon-vs04", "1"
SCOPE_LABEL = "Frame and walls only: not the carbon of a whole house"
BOUNDARY = {
    "stages": "A1-A3",
    "label": "Materials' manufacture (A1–A3, cradle to gate)",
    "not_included": ["transport to site (A4)", "construction (A5)", "use and maintenance (B1–B7)", "end of life (C1–C4)",
                     "benefits beyond the life cycle (D)"],
}
NOT_COMPUTED = ("operational energy", "lifecycle cost", "waste", "durability")
ASSUMPTIONS = (
    {"code": "FRAME_AND_WALLS_ONLY", "message": SCOPE_LABEL},
    {"code": "A1_A3_ONLY", "message": "Materials' manufacture only (A1–A3): transport, construction, use, and end of life are not included."},
    {"code": "STORED_CARBON_NOT_SUBTRACTED",
     "message": "Carbon stored in straw and timber is shown beside the total and not subtracted: whether it stays stored depends on what happens "
                "at the end of the building's life."},
    {"code": "REFERENCE_AXIS_VOLUMES", "message": "Timber volumes use reference-axis lengths, not cut lengths: joints overlap, so volumes are somewhat high."},
    {"code": "LAYER_VOLUMES", "message": "Layer volumes are net wall area times thickness; the framing layer's fill is net of framing."},
)
CARBON_INPUTS_MISSING = {"code": "CARBON_INPUTS_MISSING", "message": "Some carbon factors are missing information; no total is reported for what they affect."}
TEST_VALUES = {"code": "TEST_VALUES", "message": "Test values, not real data: these factors say nothing about a real building's carbon."}
GROUPS = ("frame", "walls", "connections")  # D137's three subtotals


class _Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False, frozen=True, populate_by_name=True, serialize_by_alias=True)


From = Literal["override", "table"]


class Boundary(_Strict):
    stages: Literal["A1-A3"]
    label: Literal["Materials' manufacture (A1–A3, cradle to gate)"]
    not_included: list[str]


class Scope(_Strict):
    label: Literal["Frame and walls only: not the carbon of a whole house"]
    not_included: list[str]


class CarbonTableInfo(_Strict):
    table: str
    version: str
    test_values: bool
    region: str
    source: str
    as_of: str


class CarbonBookInfo(_Strict):
    carbon_book_id: Uuid
    carbon_book_version: SafeInt
    as_of: str
    source: str


class Part(_Strict):
    """One part of a line or summary (§7.2): ``known`` with where its factor came from, its unit, its density and
    mass when per ``kg``, the factor range in grams per unit, and the amount range in whole kilograms; or ``missing``,
    every other field null (never 0, D075). ``region`` is the table row's; the owner's book states none."""

    status: Literal["known", "missing"]
    from_: From | None = Field(alias="from")
    unit: Literal["m3", "kg", "each"] | None
    density_kg_m3: SafeInt | None
    mass_kg: float | None  # density × volume, a double; only per kg
    low_g: SafeInt | None
    high_g: SafeInt | None
    low_kg: SafeInt | None
    high_kg: SafeInt | None
    source: str | None
    as_of: str | None
    region: str | None


class _Line(_Strict):
    key: str
    fossil: Part
    stored: Part


class TimberLine(_Line):
    kind: Literal["timber"]
    role: MemberRole
    nominal_section: str
    material_name: str
    quantity_value: float
    quantity_unit: Literal["m3"]


class ConnectionLine(_Line):
    kind: Literal["connection"]
    connection_type: ConnectionType
    quantity_value: Annotated[SafeInt, Field(ge=1)]
    quantity_unit: Literal["each"]


class AssemblyLine(_Line):
    kind: Literal["assembly"]
    assembly_label: str
    layer: str
    layer_function: LayerFunction
    material_name: str
    quantity_value: float
    quantity_unit: Literal["m3"]


class WallFramingLine(_Line):
    kind: Literal["wallframing"]
    piece_kind: PieceKind
    nominal_section: str
    material_name: str
    quantity_value: float
    quantity_unit: Literal["m3"]


LineItem = Annotated[TimberLine | ConnectionLine | AssemblyLine | WallFramingLine, Field(discriminator="kind")]


class MaterialSummary(_Strict):
    """A material's lines summed (§7.1): its total volume, its factor once, and the sums of its lines' amounts."""

    material_name: str
    volume_m3: float
    line_keys: list[str]
    fossil: Part
    stored: Part


class ConnectionSummary(_Strict):
    connection_type: ConnectionType
    count: Annotated[SafeInt, Field(ge=1)]
    fossil: Part
    stored: Part


class GroupRange(_Strict):
    """``complete``: every line's part in the group is known, and the sums; ``missing``: low and high null."""

    status: Literal["complete", "missing"]
    low_kg: SafeInt | None
    high_kg: SafeInt | None


class Subtotal(_Strict):
    group: Literal["frame", "walls", "connections"]
    fossil: GroupRange
    stored: GroupRange


class Range(_Strict):
    low_kg: SafeInt
    high_kg: SafeInt


class Stored(_Strict):
    """Carbon stored in straw and timber, gated on its own (§10.2), never netted with the fossil total."""

    coverage: Literal["none", "partial", "complete"]
    total: Range | None


class MissingItem(_Strict):
    """One missing factor per material or connection type and part, for ALT-001's data readiness list (§10.3)."""

    key: str  # "material:<name>" or "connection:<TYPE>"
    part: Literal["fossil", "stored"]
    text: str


class EmbodiedCarbonPayload(_Strict):
    model_config = ConfigDict(title="embodied_carbon payload (artifacts.md §8B)")

    boundary: Boundary
    scope: Scope
    not_computed: list[str]
    coverage: Literal["none", "partial", "complete"]  # of the fossil A1–A3 total
    carbon_table: CarbonTableInfo
    carbon_book: CarbonBookInfo | None
    line_items: list[LineItem]  # the estimate's keys and order
    materials: list[MaterialSummary]  # by material name
    connections: list[ConnectionSummary]  # by connection type
    subtotals: list[Subtotal]  # frame, walls, connections
    totals: Range | None  # fossil A1–A3, only when complete: never a partial sum
    stored: Stored
    missing: list[MissingItem]
    assumptions: list[Assumption]  # the five of §11, then the timber schedule's, then the assembly schedule's


def amount_kg(factor_g: int, quantity: float | int, density_kg_m3: int | None = None) -> int:
    """§7.3: ``factor_g × [density ×] quantity / 1000``, exact (a double's exact binary value), rounded once, half-even."""
    exact = Fraction(factor_g) * Fraction(quantity) * (Fraction(density_kg_m3) if density_kg_m3 is not None else 1) / 1000
    return round(exact)  # round() of a Fraction rounds half to even


def _utf16(text: str) -> bytes:
    return text.encode("utf-16-be")


def _missing_part() -> dict[str, Any]:
    return {"status": "missing", "from": None, "unit": None, "density_kg_m3": None, "mass_kg": None, "low_g": None, "high_g": None,
            "low_kg": None, "high_kg": None, "source": None, "as_of": None, "region": None}


# --- the factors (§7.2) -----------------------------------------------------------------------------------------


class _Factors:
    """Per material and connection type, per part: the owner's override, else the table's row, else None."""

    def __init__(self, row: dict[str, Any] | None, table: CarbonTable) -> None:
        self.table = table
        self.info: dict[str, Any] | None = None
        self.book_materials: dict[str, dict[str, Any]] = {}
        self.book_connections: dict[str, dict[str, Any]] = {}
        if row is None:
            return
        book = row["book"]
        self.info = {"carbon_book_id": row["carbon_book_id"], "carbon_book_version": row["version"], "as_of": book["as_of"], "source": book["source"]}
        for r in book.get("materials", []):
            self.book_materials[r["material"]] = {**r, "source": r.get("source") or book["source"], "as_of": r.get("as_of") or book["as_of"], "region": None}
        for r in book.get("connections", []):
            self.book_connections[r["connection_type"]] = {**r, "source": r.get("source") or book["source"], "as_of": r.get("as_of") or book["as_of"], "region": None}

    def factor(self, family: str, key: str, part: str) -> dict[str, Any] | None:
        """The factor for ``part`` (``fossil`` or ``biogenic``): unit, density, range, source, date, region, and ``from``."""
        book = (self.book_materials if family == "material" else self.book_connections).get(key)
        table = (self.table.materials if family == "material" else self.table.connections).get(key)
        for origin, row in (("override", book), ("table", table)):
            if row is not None and row.get(part) is not None:
                return {"from": origin, "unit": row["unit"], "density_kg_m3": row.get("density_kg_m3") if row["unit"] == "kg" else None,
                        "low_g": row[part]["low_g"], "high_g": row[part]["high_g"], "source": row["source"], "as_of": row["as_of"], "region": row["region"]}
        return None


def _part(factor: dict[str, Any] | None, quantity: float | int) -> dict[str, Any]:
    if factor is None:
        return _missing_part()
    density = factor["density_kg_m3"]
    return {"status": "known", **factor, "mass_kg": float(density) * quantity if density is not None else None,
            "low_kg": amount_kg(factor["low_g"], quantity, density), "high_kg": amount_kg(factor["high_g"], quantity, density)}


# --- the lines (§7.1; D166) -------------------------------------------------------------------------------------


def _lines(schedule: dict[str, Any], assemblies: dict[str, Any]) -> list[dict[str, Any]]:
    lines = []
    for a in schedule["aggregates"]:
        lines.append({"kind": "timber", "key": f"timber.{a['role']}.{a['nominal_section']}", "role": a["role"], "nominal_section": a["nominal_section"],
                      "material_name": a["material_name"], "quantity_value": a["volume_m3"], "quantity_unit": "m3"})
    per_type: dict[str, int] = {}
    for a in schedule["connection_aggregates"]:  # one line per type in use (D054)
        per_type[a["connection_type"]] = per_type.get(a["connection_type"], 0) + a["count"]
    for connection_type, count in per_type.items():
        lines.append({"kind": "connection", "key": f"connection.{connection_type}", "connection_type": connection_type,
                      "quantity_value": count, "quantity_unit": "each"})
    for a in assemblies["layer_aggregates"]:  # the fill net of framing too (D082)
        lines.append({"kind": "assembly", "key": f"assembly.{a['assembly_label']}.{a['layer']}", "assembly_label": a["assembly_label"], "layer": a["layer"],
                      "layer_function": a["function"], "material_name": a["material_name"], "quantity_value": a["volume_m3"], "quantity_unit": "m3"})
    for a in assemblies["framing_aggregates"]:
        lines.append({"kind": "wallframing", "key": f"wallframing.{a['piece_kind']}.{a['nominal_section']}", "piece_kind": a["piece_kind"],
                      "nominal_section": a["nominal_section"], "material_name": a["material_name"], "quantity_value": a["volume_m3"], "quantity_unit": "m3"})
    lines.sort(key=lambda line: _utf16(line["key"]))
    return lines


def _group(line: dict[str, Any]) -> str:
    return {"timber": "frame", "connection": "connections"}.get(line["kind"], "walls")


def _range(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """Sums of rounded amounts when every part is known (vacuously, with none), else missing."""
    if any(p["status"] == "missing" for p in parts):
        return {"status": "missing", "low_kg": None, "high_kg": None}
    return {"status": "complete", "low_kg": sum(p["low_kg"] for p in parts), "high_kg": sum(p["high_kg"] for p in parts)}


def _coverage(parts: list[dict[str, Any]]) -> str:
    if not any(p["status"] == "known" for p in parts):
        return "none"
    return "partial" if any(p["status"] == "missing" for p in parts) else "complete"


def _summary_part(factor: dict[str, Any] | None, parts: list[dict[str, Any]], volume: float) -> dict[str, Any]:
    """A material's part: its factor once, and the sums of its lines' rounded amounts (so they equal what is shown)."""
    if factor is None:
        return _missing_part()
    density = factor["density_kg_m3"]
    return {"status": "known", **factor, "mass_kg": float(density) * volume if density is not None else None,
            "low_kg": sum(p["low_kg"] for p in parts), "high_kg": sum(p["high_kg"] for p in parts)}


def _words(family: str, key: str) -> str:
    return key.lower() if family == "material" else _CONNECTION_WORDS.get(key, key.lower().replace("_", " "))


def build_embodied_carbon(
    schedule: dict[str, Any], assemblies: dict[str, Any], carbon_book: dict[str, Any] | None, table: CarbonTable
) -> tuple[str, dict[str, Any], tuple[dict, ...]]:
    """(status, payload, warnings) from the two schedules' selected lists (§12.3), the project's stored carbon book
    row (or None), and the carbon table."""
    factors = _Factors(carbon_book, table)
    lines = _lines(schedule, assemblies)
    for line in lines:
        family, key = ("connection", line["connection_type"]) if line["kind"] == "connection" else ("material", line["material_name"])
        line["fossil"] = _part(factors.factor(family, key, "fossil"), line["quantity_value"])
        line["stored"] = _part(factors.factor(family, key, "biogenic"), line["quantity_value"])

    materials: list[dict[str, Any]] = []
    for name in sorted({line["material_name"] for line in lines if line["kind"] != "connection"}, key=_utf16):
        own = [line for line in lines if line["kind"] != "connection" and line["material_name"] == name]
        volume = 0.0
        for line in own:  # line order
            volume += line["quantity_value"]
        materials.append({"material_name": name, "volume_m3": volume, "line_keys": [line["key"] for line in own],
                          "fossil": _summary_part(factors.factor("material", name, "fossil"), [line["fossil"] for line in own], volume),
                          "stored": _summary_part(factors.factor("material", name, "biogenic"), [line["stored"] for line in own], volume)})
    connections = [{"connection_type": line["connection_type"], "count": line["quantity_value"], "fossil": line["fossil"], "stored": line["stored"]}
                   for line in lines if line["kind"] == "connection"]

    missing: list[dict[str, Any]] = []
    for family, entries, key_field in (("material", materials, "material_name"), ("connection", connections, "connection_type")):
        for entry in entries:
            for part, word in (("fossil", "Carbon factor"), ("stored", "Stored-carbon factor")):
                if entry[part]["status"] == "missing":
                    missing.append({"key": f"{family}:{entry[key_field]}", "part": part, "text": f"{word} for {_words(family, entry[key_field])}"})

    subtotals = [{"group": g, "fossil": _range([line["fossil"] for line in lines if _group(line) == g]),
                  "stored": _range([line["stored"] for line in lines if _group(line) == g])} for g in GROUPS]
    fossil_parts, stored_parts = [line["fossil"] for line in lines], [line["stored"] for line in lines]
    coverage, stored_coverage = _coverage(fossil_parts), _coverage(stored_parts)
    totals = _range(fossil_parts) if coverage == "complete" else None
    stored_total = _range(stored_parts) if stored_coverage == "complete" else None
    payload = {
        "boundary": {**BOUNDARY, "not_included": list(BOUNDARY["not_included"])},
        "scope": {"label": SCOPE_LABEL, "not_included": list(NOT_INCLUDED)},
        "not_computed": list(NOT_COMPUTED),
        "coverage": coverage,
        "carbon_table": table.info(),
        "carbon_book": factors.info,
        "line_items": lines,
        "materials": materials,
        "connections": connections,
        "subtotals": subtotals,
        "totals": None if totals is None else {"low_kg": totals["low_kg"], "high_kg": totals["high_kg"]},
        "stored": {"coverage": stored_coverage, "total": None if stored_total is None else {"low_kg": stored_total["low_kg"], "high_kg": stored_total["high_kg"]}},
        "missing": missing,
        "assumptions": [*(dict(a) for a in ASSUMPTIONS), *(dict(a) for a in (*schedule["assumptions"], *assemblies["assumptions"]))],
    }
    warnings: list[dict] = []
    if missing:
        warnings.append(CARBON_INPUTS_MISSING)
    in_design = {f"material:{m['material_name']}" for m in materials} | {f"connection:{c['connection_type']}" for c in connections}
    unused = sorted(({f"material:{k}" for k in factors.book_materials} | {f"connection:{k}" for k in factors.book_connections}) - in_design, key=_utf16)
    if unused:
        warnings.append({"code": "CARBON_ROWS_UNUSED", "message": "Carbon book rows match nothing in the design: " + ", ".join(unused) + "."})
    if table.test_values:
        warnings.append(TEST_VALUES)
    status = "UNAVAILABLE" if coverage == "none" else "CURRENT"
    return status, EmbodiedCarbonPayload.model_validate(payload).model_dump(mode="json", by_alias=True), tuple(warnings)


# --- selection, external inputs, derivation (§12.3–§12.5) --------------------------------------------------------


def select_embodied_carbon(upstream: Mapping[str, Outcome]) -> dict[str, Any]:
    """§12.3 (D061): exactly what the builder reads, projected: per aggregate its role or kind, section, material, and
    volume (not counts or lengths); per layer its label, layer, function, material, and volume (not areas or
    thicknesses); per connection pair its type and count; both assumptions lists. Null for a schedule not CURRENT."""
    selection: dict[str, Any] = {}
    timber = upstream.get("timber_schedule")
    if timber is None or timber.status != "CURRENT" or timber.payload is None:
        selection["timber_schedule"] = None
    else:
        p = timber.payload
        selection["timber_schedule"] = {
            "aggregates": [{k: a[k] for k in ("role", "nominal_section", "material_name", "volume_m3")} for a in p["aggregates"]],
            "connection_aggregates": [{k: a[k] for k in ("connection_type", "count")} for a in p["connection_aggregates"]],
            "assumptions": p["assumptions"],
        }
    assembly = upstream.get("assembly_schedule")
    if assembly is None or assembly.status != "CURRENT" or assembly.payload is None:
        selection["assembly_schedule"] = None
    else:
        p = assembly.payload
        selection["assembly_schedule"] = {
            "layer_aggregates": [{k: a[k] for k in ("assembly_label", "layer", "function", "material_name", "volume_m3")} for a in p["layer_aggregates"]],
            "framing_aggregates": [{k: a[k] for k in ("piece_kind", "nominal_section", "material_name", "volume_m3")} for a in p["framing_aggregates"]],
            "assumptions": p["assumptions"],
        }
    return selection


def external_inputs(row: dict[str, Any] | None, table: CarbonTable) -> dict[str, Any]:
    """§12.4: the table's and the book's identities are fingerprinted; their rows are context only (``_table``,
    ``_book``), fixed by them."""
    overrides = None if row is None else {"carbon_book_id": row["carbon_book_id"], "carbon_book_version": row["version"]}
    return {"carbon_table": table.identity(), "overrides": overrides, "_book": row, "_table": table}


def _derive(context: DerivationContext) -> Outcome:
    selection, external = context.selection, context.external
    status, payload, warnings = build_embodied_carbon(selection["timber_schedule"], selection["assembly_schedule"], external["_book"], external["_table"])
    return Outcome(status, payload, warnings)


def carbon_derivation(settings: Any = None) -> Derivation:
    """`embodied_carbon`, reading the carbon table ``settings`` (an ``EstimatingSettings``) names; from the environment
    when none is given (``HOMEDESIGN_ESTIMATING_TABLES``, §6.4)."""
    from .settings import EstimatingSettings

    table = (settings or EstimatingSettings.from_env()).carbon_table()

    def _external(tx: Any, project_id: str) -> dict[str, Any]:
        return external_inputs(tx.get_carbon_book(project_id), table)

    return Derivation("embodied_carbon", GENERATOR_ID, GENERATOR_VERSION, select_embodied_carbon, _derive,
                      depends_on=("timber_schedule", "assembly_schedule"), external_inputs=_external)
