"""The `structural_checks` payload (ANL-001 §10, §11.2; artifacts.md §8A). Pydantic-authoritative (D028).

SI throughout (kN, m, kPa, MPa; D026), with the published values kept beside them (psf, psi). Members in
`generation_key` order. Every member has exactly one result in D134's words; only checked members carry the
detail an engineer needs to redo each check.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from homedesign.model.schema import MemberRole, Uuid
from homedesign.timber.schedule import Assumption

Result = Literal["within_estimated_loads", "over_capacity", "not_checked", "missing_information"]
CheckKind = Literal["bending", "shear", "compression", "bending_compression", "tension_bending", "deflection_live", "deflection_total"]
LoadType = Literal["D", "L", "Lr", "S"]
SnowCase = Literal["balanced", "unbalanced-wind-from-south", "unbalanced-wind-from-north", "minimum"]


class _Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False, frozen=True)


class ChecksUnits(_Strict):
    force: Literal["kN"] = "kN"
    length: Literal["m"] = "m"
    pressure: Literal["kPa"] = "kPa"
    stress: Literal["MPa"] = "MPa"
    moment: Literal["kN·m"] = "kN·m"


class ChecksSummary(_Strict):
    members: int
    checked: int
    within_estimated_loads: int
    over_capacity: int
    not_checked: int
    missing_information: int
    connections_not_checked: int
    text: str


class GoverningCheck(_Strict):
    check: CheckKind
    combination: str
    snow_case: SnowCase | None = None
    ratio: float | None = None  # absent when a compressed rafter's load reaches its buckling stress (over capacity)


class MemberCheck(_Strict):
    """The governing combination of one kind of check: its demand, its adjusted capacity, and the ratio.

    Demands are forces, moments, and deflections; the stresses follow from them and ``b_m`` × ``d_m``. CD is the
    combination's load duration factor (absent for deflection), CP the column stability factor where it applies.
    """

    check: CheckKind
    combination: str
    snow_case: SnowCase | None = None
    CD: float | None = None
    demand: dict[str, float]
    capacity: dict[str, float]
    ratio: float | None = None


class MemberLoad(_Strict):
    """Loads of one type (and snow case) on the member: transverse loads along its span, or an axial force.

    Rafters' transverse loads are on the horizontal projection, from the foot. ``uniform``: [from_m, to_m, kN_m];
    ``points``: [x_m, kN]; ``axial_kN``: a post's compression or a tie's tension.
    """

    type: LoadType
    snow_case: SnowCase | None = None
    parts: list[str]
    uniform: list[list[float]] | None = None
    points: list[list[float]] | None = None
    axial_kN: float | None = None


class MemberCalculation(_Strict):
    """Everything an engineer needs to redo the member's checks (D134). The span is the axis length, a rafter's
    horizontal projection (its length is ``le1_m``), or a post's story height."""

    span_m: float
    tributary_width_m: float | None = None
    b_m: float
    d_m: float
    size_class: Literal["dimension", "beams-and-stringers", "posts-and-timbers"]
    grade: str
    grade_assumed: bool
    design_value_row: int  # index into basis.design_value_rows
    factors: dict[str, float]
    loads: list[MemberLoad]
    checks: list[MemberCheck]


class MemberCheckResult(_Strict):
    member_id: Uuid
    generation_key: str
    role: MemberRole
    result: Result
    reason: str | None = None  # not_checked: one reason
    missing: list[str] | None = None  # missing_information: what is missing
    advice: str | None = None  # over_capacity: D134's advice
    governing: GoverningCheck | None = None
    calculation: int | None = None  # checked members: index into ``calculations``, shared by members whose calculations are identical
    inputs: dict[str, float] | None = None  # members without a calculation: what the checks read of them (length_m, b_m, d_m, tributary)


class NotCheckedTopic(_Strict):
    topic: str
    summary: str
    detail: str


class ChecksReported(_Strict):
    value: str
    unit: str


class ChecksSource(_Strict):
    provider: str
    version: str
    test_values: bool


class ChecksSiteSnow(_Strict):
    status: Literal["found", "unsupported", "not_available"]
    reason: str | None
    standard: str
    risk_category: int
    ground_snow_load_kpa: float | None
    reported: ChecksReported | None
    source: ChecksSource
    retrieved_on: str | None  # D153: the UTC day of a found load's lookup


class ChecksSiteElevation(_Strict):
    status: Literal["found", "not_available"]
    reason: str | None
    elevation_m: float | None
    reported: ChecksReported | None
    source: ChecksSource


class ChecksSite(_Strict):
    snow: ChecksSiteSnow
    elevation: ChecksSiteElevation


class UnbalancedSnow(_Strict):
    W2: float
    gamma_kn_m3: float
    hd_m: float
    surcharge_kpa: float
    extent_m: float


class SnowBasis(_Strict):
    Ce: float
    Ct: float
    Cs: float
    pg_kpa: float
    pf_kpa: float
    ps_kpa: float
    pm_kpa: float | None
    unbalanced: UnbalancedSnow | None
    unbalanced_note: str
    cases: list[SnowCase]


class AnalysisTable(_Strict):
    table: str
    version: str
    test_values: bool
    source: str


class DeadLoadUsed(_Strict):
    material: str
    kind: Literal["density", "buildup"]
    value: float
    unit: Literal["kg/m3", "kPa"]
    per: str | None
    source: Literal["table", "design"]
    cite: str | None


class WallLayer(_Strict):
    material: str
    thickness_m: float


class WallFraming(_Strict):
    material: str
    volume_m3: float


class WallBasis(_Strict):
    generation_key: str
    length_m: float
    height_m: float
    layers: list[WallLayer]  # exterior to interior
    framing: list[WallFraming]  # framing pieces' volume by material, in the pieces' order


class ChecksBasis(_Strict):
    standards: list[str]
    method: str
    design: Literal["ASD"]
    pitch_rad: float
    eave_overhang_m: float
    walls: list[WallBasis]  # Level 1 walls' quantities (no density needed)
    site: ChecksSite | None
    snow: SnowBasis | None
    live_loads: dict[str, float | str]
    tables: list[AnalysisTable]
    design_value_rows: list[dict]
    factors: dict[str, float]  # the adjustment factors that are 1.0 for every member (§8.2)
    dead_loads: list[DeadLoadUsed]


class StructuralChecksPayload(_Strict):
    model_config = ConfigDict(title="structural_checks payload (artifacts.md §8A)")

    units: ChecksUnits
    assurance: Literal["automated-preliminary"]
    summary: ChecksSummary
    members: list[MemberCheckResult]
    calculations: list[MemberCalculation]  # in order of first use
    not_checked: list[NotCheckedTopic]
    basis: ChecksBasis
    assumptions: list[Assumption]
