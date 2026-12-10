"""The project's price book: the owner's overrides of the price table (artifacts.md §8.2; EST-001 §5; EST-002 §7.3).

``format`` 2 (EST-002, D136): per-line rows whose ``material`` and ``labor`` are each optional low–high ranges (labor
may be ``"included"``), the three allowances entered or excluded with a reason, a contingency range in basis
points, and an estimate-wide ``labor_excluded`` with a reason (D160). The route accepts only ``format`` 2. Books
stored in VS-01's shape (``unit_price_minor`` per row, no ``format``) stay as stored and are read as material
prices of zero width (D162, ``LegacyPriceBook``).

Errors use D035 codes with D036 paths relative to the book. As in snapshot validation, only the earliest failing
stage's issues are reported: shape and type (stage 1), duplicate row keys and units that do not match their key
family (stage 2, DUPLICATE_PRICE_KEY and PRICE_UNIT_MISMATCH, ART-002 §7.3), then values (stage 3: OUT_OF_RANGE for
a negative amount, a low above its high, or a contingency above 100%). A blank exclusion reason is EMPTY_TEXT, in stage 1.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal, Union

from pydantic import AfterValidator, BaseModel, ConfigDict, Discriminator, Field, Tag, ValidationError
from pydantic_core import PydanticCustomError

from homedesign.model import codes
from homedesign.model.codes import Stage
from homedesign.model.paths import render
from homedesign.model.schema import SafeInt
from homedesign.model.validation import ValidationResult, _Collector, code_for_pydantic_error, message_for

DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"
MAX_BP = 10000  # 100%


def _calendar_date(value: str) -> str:
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise PydanticCustomError("invalid_timestamp", "as_of must be a valid ISO date.") from exc
    return value


IsoDate = Annotated[str, Field(pattern=DATE_PATTERN), AfterValidator(_calendar_date)]


def _not_blank(value: str) -> str:
    if not value.strip():
        raise PydanticCustomError("empty_text", "A reason needs a character that is not white space.")
    return value


Reason = Annotated[str, AfterValidator(_not_blank)]  # EMPTY_TEXT when blank (API-002 §11's code)


class _Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False, frozen=True)


# ART-002 §7.3, ART-003 §7.2: the unit each key family requires. Keys of other families take any unit and are unused.
UNIT_BY_FAMILY = {"timber.": "m", "connection.": "each", "assembly.": "m2", "wallframing.": "m"}
Unit = Literal["m", "each", "m2"]  # per meter, per piece, per square meter


class MoneyRange(_Strict):
    """USD cents per unit, ``low_minor <= high_minor``; a point price is a range of zero width (D136)."""

    low_minor: SafeInt
    high_minor: SafeInt


def _labor_tag(value: Any) -> str:
    return "included" if isinstance(value, str) else "range"


LaborPrice = Annotated[Union[Annotated[MoneyRange, Tag("range")], Annotated[Literal["included"], Tag("included")]], Discriminator(_labor_tag)]


class OverrideRow(_Strict):
    """Replaces only the parts it gives (D136); ``source`` and ``as_of`` fall back to the book's."""

    key: str
    unit: Unit
    material: MoneyRange | None = None
    labor: LaborPrice | None = None
    source: str | None = None
    as_of: IsoDate | None = None
    note: str | None = None


class AllowanceEntry(_Strict):
    low_minor: SafeInt
    high_minor: SafeInt
    source: str | None = None


class AllowanceExcluded(_Strict):
    excluded: Reason = Field(description="The owner's reason, not empty (D136).")


def _allowance_tag(value: Any) -> str:
    """Validation sees a dict, serialization the model."""
    return "excluded" if isinstance(value, AllowanceExcluded) or (isinstance(value, dict) and "excluded" in value) else "entry"


Allowance = Annotated[Union[Annotated[AllowanceEntry, Tag("entry")], Annotated[AllowanceExcluded, Tag("excluded")]], Discriminator(_allowance_tag)]


class Allowances(_Strict):
    """Per category, an entered range or an exclusion with a reason; an absent category takes the table's row (§8)."""

    subcontractors: Allowance | None = None
    site_work: Allowance | None = None
    permits: Allowance | None = None


class ContingencyOverride(_Strict):
    low_bp: SafeInt = Field(description="Basis points: 1000 is 10%.")
    high_bp: SafeInt
    source: str | None = None


class LaborExcluded(_Strict):
    reason: Reason = Field(description="Not empty, for example \"owner-builder: our own labor\" (D160).")


class PriceBook(_Strict):
    """A project's price book as submitted: the owner's overrides (artifacts.md §8.2; EST-002 §7.3)."""

    model_config = ConfigDict(title="Price book (artifacts.md §8.2)")

    format: Literal[2]
    currency: Literal["USD"]
    as_of: IsoDate
    source: str
    geography: str
    rows: list[OverrideRow]
    allowances: Allowances = Allowances()
    contingency: ContingencyOverride | None = None
    labor_excluded: LaborExcluded | None = None


class LegacyPriceRow(_Strict):
    key: str
    unit: Unit
    unit_price_minor: SafeInt


class LegacyPriceBook(_Strict):
    """A VS-01 book as stored (no ``format``): each row is read as a material price of zero width (D162).

    Never accepted by the route; stored versions are never rewritten."""

    model_config = ConfigDict(title="VS-01 price book, as stored (artifacts.md §8.2; D162)")

    currency: Literal["USD"]
    as_of: str
    source: str
    geography: str
    rows: list[LegacyPriceRow]


def is_legacy(book: dict[str, Any]) -> bool:
    return "format" not in book


_UNIONS = {"subcontractors": ("entry", "excluded"), "site_work": ("entry", "excluded"), "permits": ("entry", "excluded"), "labor": ("range", "included")}


def _untagged(loc: tuple) -> list:
    """Drop the tag Pydantic inserts right after a tagged union's field (an allowance, a row's labor)."""
    out: list = []
    for k, step in enumerate(loc):
        if k > 0 and isinstance(loc[k - 1], str) and step in _UNIONS.get(loc[k - 1], ()):
            continue
        out.append(step)
    return out


def validate_price_book(value: Any) -> tuple[PriceBook | None, ValidationResult | None]:
    try:
        book = PriceBook.model_validate(value)
    except ValidationError as exc:
        out = _Collector()
        seen = set()
        for error in exc.errors(include_url=False):
            path = render(_untagged(error["loc"]))
            code = codes.EMPTY_TEXT if error["type"] == "empty_text" else code_for_pydantic_error(error)
            if error["type"] == "string_pattern_mismatch" and (error.get("ctx") or {}).get("pattern") == DATE_PATTERN:
                code = codes.INVALID_TIMESTAMP
            if (path, code) not in seen:
                seen.add((path, code))
                out.add(path, code, message_for(code), None if error["type"] == "missing" else error.get("input"))
        return None, out.result(Stage.SYNTACTIC)

    out = _Collector()
    first: dict[str, int] = {}
    for k, row in enumerate(book.rows):
        if row.key in first:
            out.add(f"rows[{k}].key", codes.DUPLICATE_PRICE_KEY, "Price book row keys must be unique.", row.key, [f"rows[{first[row.key]}].key"])
        else:
            first[row.key] = k
        for prefix, unit in UNIT_BY_FAMILY.items():
            if row.key.startswith(prefix) and row.unit != unit:
                out.add(f"rows[{k}].unit", codes.PRICE_UNIT_MISMATCH, f"A row whose key starts with {prefix!r} must use unit {unit!r}.", row.unit, [f"rows[{k}].key"])
    if (result := out.result(Stage.REFERENTIAL)) is not None:
        return None, result

    out = _Collector()

    def money(path: str, low: int, high: int, low_name: str = "low_minor", high_name: str = "high_minor", limit: int | None = None) -> None:
        for name, value in ((low_name, low), (high_name, high)):
            if value < 0:
                out.add(f"{path}.{name}", codes.OUT_OF_RANGE, "Amounts must not be negative.", value)
            elif limit is not None and value > limit:
                out.add(f"{path}.{name}", codes.OUT_OF_RANGE, "A contingency must not be above 100% (10000 basis points).", value)
        if low > high:
            out.add(f"{path}.{low_name}", codes.OUT_OF_RANGE, f"The low end must not be above the high end.", low, [f"{path}.{high_name}"])

    for k, row in enumerate(book.rows):
        if row.material is not None:
            money(f"rows[{k}].material", row.material.low_minor, row.material.high_minor)
        if isinstance(row.labor, MoneyRange):
            money(f"rows[{k}].labor", row.labor.low_minor, row.labor.high_minor)
    for category in ("subcontractors", "site_work", "permits"):
        entry = getattr(book.allowances, category)
        if isinstance(entry, AllowanceEntry):
            money(f"allowances.{category}", entry.low_minor, entry.high_minor)
    if book.contingency is not None:
        money("contingency", book.contingency.low_bp, book.contingency.high_bp, "low_bp", "high_bp", MAX_BP)
    if (result := out.result(Stage.GEOMETRIC)) is not None:
        return None, result
    return book, None
