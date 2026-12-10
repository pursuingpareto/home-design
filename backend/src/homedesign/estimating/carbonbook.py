"""The project's carbon book: the owner's overrides of the carbon table (ENV-001 §8; D167).

Kept like the price book and apart from it: append-only versions per project with a stable ``carbon_book_id``, set
by ``PUT …/carbon-book``, never a command, so no revision. ``format`` 1: rows per material (by the model's material
name) and per connection type, each replacing only the parts it gives (``fossil``, ``biogenic``) in integer grams
CO2e per unit; a ``kg`` row needs its density; ``source`` and ``as_of`` fall back to the book's.

Errors use D035 codes with D036 paths relative to the book, and only the earliest failing stage is reported: shape
and type (stage 1; blank text is EMPTY_TEXT), then DUPLICATE_FACTOR_KEY and FACTOR_UNIT_MISMATCH (stage 2: a material
row per ``m3`` or ``kg``, a ``kg`` row with its density and only a ``kg`` row with one, a connection row per
``each``), then OUT_OF_RANGE (stage 3: a negative factor, a low above its high, a density not above 0).
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, ValidationError
from pydantic_core import PydanticCustomError

from homedesign.model import codes
from homedesign.model.codes import Stage
from homedesign.model.connections import ConnectionType
from homedesign.model.paths import render
from homedesign.model.schema import SafeInt
from homedesign.model.validation import ValidationResult, _Collector, code_for_pydantic_error, message_for

from .pricebook import DATE_PATTERN, IsoDate


def _not_blank(value: str) -> str:
    if not value.strip():
        raise PydanticCustomError("empty_text", "Text needs a character that is not white space.")
    return value


Text = Annotated[str, AfterValidator(_not_blank)]  # EMPTY_TEXT when blank (EST-002 §21)
FactorUnit = Literal["m3", "kg", "each"]


class _Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False, frozen=True)


class FactorRange(_Strict):
    """Grams CO2e per unit, ``low_g <= high_g``; a point value is a range of zero width (§6.1)."""

    low_g: SafeInt
    high_g: SafeInt


class MaterialFactor(_Strict):
    """A material's factors, by the model's material name exactly; per ``m3``, or per ``kg`` with its density."""

    material: Text
    unit: FactorUnit
    density_kg_m3: SafeInt | None = None
    fossil: FactorRange | None = None
    biogenic: FactorRange | None = None
    source: Text | None = None
    as_of: IsoDate | None = None
    note: Text | None = None


class ConnectionFactor(_Strict):
    """A connection type's factors, per ``each``."""

    connection_type: ConnectionType
    unit: FactorUnit
    fossil: FactorRange | None = None
    biogenic: FactorRange | None = None
    source: Text | None = None
    as_of: IsoDate | None = None
    note: Text | None = None


class CarbonBook(_Strict):
    """A project's carbon book as submitted: the owner's carbon factors (artifacts.md §8B; ENV-001 §8; D167)."""

    model_config = ConfigDict(title="Carbon book (artifacts.md §8B)")

    format: Literal[1]
    as_of: IsoDate
    source: Text
    materials: list[MaterialFactor] = []
    connections: list[ConnectionFactor] = []


def validate_carbon_book(value: Any) -> tuple[CarbonBook | None, ValidationResult | None]:
    try:
        book = CarbonBook.model_validate(value)
    except ValidationError as exc:
        out = _Collector()
        seen = set()
        for error in exc.errors(include_url=False):
            path = render(list(error["loc"]))
            code = codes.EMPTY_TEXT if error["type"] == "empty_text" else code_for_pydantic_error(error)
            if error["type"] == "string_pattern_mismatch" and (error.get("ctx") or {}).get("pattern") == DATE_PATTERN:
                code = codes.INVALID_TIMESTAMP
            if (path, code) not in seen:
                seen.add((path, code))
                out.add(path, code, message_for(code), None if error["type"] == "missing" else error.get("input"))
        return None, out.result(Stage.SYNTACTIC)

    out = _Collector()
    first: dict[str, int] = {}
    for k, row in enumerate(book.materials):
        where = f"materials[{k}]"
        if row.material in first:
            out.add(f"{where}.material", codes.DUPLICATE_FACTOR_KEY, "Carbon book rows must name each material once.", row.material,
                    [f"materials[{first[row.material]}].material"])
        else:
            first[row.material] = k
        if row.unit not in ("m3", "kg"):
            out.add(f"{where}.unit", codes.FACTOR_UNIT_MISMATCH, "A material row must use unit 'm3' or 'kg'.", row.unit, [f"{where}.material"])
        elif row.unit == "kg" and row.density_kg_m3 is None:
            out.add(f"{where}.density_kg_m3", codes.FACTOR_UNIT_MISMATCH, "A row per kg needs its density (density_kg_m3).", None, [f"{where}.unit"])
        elif row.unit == "m3" and row.density_kg_m3 is not None:
            out.add(f"{where}.density_kg_m3", codes.FACTOR_UNIT_MISMATCH, "Only a row per kg takes a density.", row.density_kg_m3, [f"{where}.unit"])
    types: dict[str, int] = {}
    for k, connection in enumerate(book.connections):
        where = f"connections[{k}]"
        if connection.connection_type in types:
            out.add(f"{where}.connection_type", codes.DUPLICATE_FACTOR_KEY, "Carbon book rows must name each connection type once.",
                    connection.connection_type, [f"connections[{types[connection.connection_type]}].connection_type"])
        else:
            types[connection.connection_type] = k
        if connection.unit != "each":
            out.add(f"{where}.unit", codes.FACTOR_UNIT_MISMATCH, "A connection row must use unit 'each'.", connection.unit, [f"{where}.connection_type"])
    if (result := out.result(Stage.REFERENTIAL)) is not None:
        return None, result

    out = _Collector()

    def factor(path: str, value: FactorRange | None) -> None:
        if value is None:
            return
        for name in ("low_g", "high_g"):
            if getattr(value, name) < 0:
                out.add(f"{path}.{name}", codes.OUT_OF_RANGE, "Carbon factors must not be negative.", getattr(value, name))
        if value.low_g > value.high_g:
            out.add(f"{path}.low_g", codes.OUT_OF_RANGE, "The low end must not be above the high end.", value.low_g, [f"{path}.high_g"])

    for k, row in enumerate(book.materials):
        if row.density_kg_m3 is not None and row.density_kg_m3 <= 0:
            out.add(f"materials[{k}].density_kg_m3", codes.OUT_OF_RANGE, "A density must be above 0.", row.density_kg_m3)
        factor(f"materials[{k}].fossil", row.fossil)
        factor(f"materials[{k}].biogenic", row.biogenic)
    for k, connection in enumerate(book.connections):
        factor(f"connections[{k}].fossil", connection.fossil)
        factor(f"connections[{k}].biogenic", connection.biogenic)
    if (result := out.result(Stage.GEOMETRIC)) is not None:
        return None, result
    return book, None
