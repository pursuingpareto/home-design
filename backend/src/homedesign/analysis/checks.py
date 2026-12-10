"""NDS 2024 member checks and the `structural_checks` builder (ANL-001 §5, §8, §10, §11.2; D147–D155).

ASD: each combination's capacity uses the load duration factor CD of its shortest-duration load. A member is
"Over capacity" when any ratio exceeds 1.0 (compared as doubles), otherwise "Within estimated loads"; its
governing check is the largest ratio. No result is ever a verdict for the house (D134).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from homedesign.model.jcs import canonical_json
from homedesign.site.providers import RISK_CATEGORY, STANDARD

from .beam import SpanLoads, combine, solve
from .frame import (
    FLOOR_BUILDUP_NEED,
    NO_PURLINS_NEED,
    ROOF_BUILDUP_NEED,
    SNOW_NEED,
    FrameModel,
    Materials,
    Member,
    UnsupportedLayout,
)
from .loads import (
    CE,
    COMBINATIONS,
    CS,
    CT,
    D,
    FLOOR_LIVE_KPA,
    FLOOR_LIVE_PSF,
    L,
    LR,
    ROOF_LIVE_KPA,
    ROOF_LIVE_PSF,
    S,
    SNOW_CASE_ORDER,
    SNOW_SERVICE_FACTOR,
    W2,
    Snow,
)
from .payload import MemberCalculation, MemberCheckResult, StructuralChecksPayload
from .tables import BEAMS_AND_STRINGERS, DIMENSION, POSTS_AND_TIMBERS, SIZE_CLASS_NAMES, DesignValues, TableSet, species_name
from .units import INCH_M

METHOD = "anl-gravity-1"
STANDARDS = ["ASCE/SEI 7-22", "NDS 2024"]
OVER_CAPACITY_ADVICE = "needs a larger member or a professional's design"
LOWEST_GRADE_NOTE = "Checks assume the lowest structural grade; graded timber may do better."
TEST_VALUES_WARNING = {"code": "TEST_VALUES", "message": "Test values, not real data: these results say nothing about a real building."}

# §5.1–§5.2 and §10.3: the one-line reasons.
UNSUPPORTED_LAYOUT = "This frame layout is not supported by the checks"
NO_PURLINS = "Nothing in the design carries the roof surface between rafters (no purlins)"
NO_SPECIES = "The material is not a timber species the checks know"
OUT_OF_RANGE = "Outside the range the method covers"
SILL_REASON = "Sills bear on the foundation, which is not modeled"
BRACE_REASON = "Knee braces resist wind and other sideways loads, which are not checked yet"
CASE_STUDY = "This site needs a site-specific snow study"
ALASKA = "Alaska's local snow values are not supported"
OTHER_STANDARD = f"The site's snow load is not for {STANDARD}, Risk Category II, which the checks use"
NO_SITE = "No site set: the snow load depends on where the house is"
NOT_AVAILABLE = "The site's snow load is not available"
NOT_AVAILABLE_REASONS = {
    "not_configured": "the snow-load lookup is not set up",
    "service_failed": "the lookup failed; set the site again to retry",
    "limit_at_service": "the lookup failed; set the site again to retry",
    "no_value": "the lookup gave no usable snow load",
    "unrecognized_reply": "the lookup gave no usable snow load",
}

CHECKED_ROLES = ("FLOOR_JOIST", "BEAM", "PURLIN", "PRINCIPAL_RAFTER", "POST")
KCR = {DIMENSION: 1.5, BEAMS_AND_STRINGERS: 2.0, POSTS_AND_TIMBERS: 2.0}  # NDS 3.5.2 (D150)
LIMITS = {"floor": (360, 240), "roof": (240, 180)}  # IBC 2024 Table 1604.3 as commonly used (D150): live, total
C_SAWN = 0.8  # NDS 3.7.1: c for sawn lumber
SIZE_TOLERANCE_IN = 1e-6


@dataclass(frozen=True)
class SiteView:
    """What the checks read of the site: its fingerprint fragment and a found load's UTC day (§11.4; D153)."""

    fragment: dict[str, Any] | None  # SiteInputs.fingerprint_fragment()["site"], or None with no site
    retrieved_on: str | None


def retrieved_on(retrieved_at: str | None) -> str | None:
    if retrieved_at is None:
        return None
    return datetime.fromisoformat(retrieved_at.replace("Z", "+00:00")).astimezone(UTC).date().isoformat()


# --- the site's snow load (§10.3) --------------------------------------------------------------


def snow_need_state(site: SiteView) -> tuple[str, str | None]:
    """("ok", None), ("missing", text), or ("not_checked", reason) for the members that need the snow load."""
    if site.fragment is None:
        return "missing", NO_SITE
    snow = site.fragment["snow"]
    if snow["status"] == "not_available":
        return "missing", f"{NOT_AVAILABLE}: {NOT_AVAILABLE_REASONS.get(snow['reason'], 'the lookup gave no usable snow load')}"
    if snow["status"] == "unsupported":
        return "not_checked", CASE_STUDY if snow["reason"] == "case_study" else ALASKA
    if snow["standard"] != STANDARD or snow["risk_category"] != RISK_CATEGORY:
        return "not_checked", OTHER_STANDARD
    return "ok", None


# --- NDS helpers (§8) --------------------------------------------------------------------------


def size_class(b: float, d: float) -> str:
    """§8.1, from actual sizes in inches: b < 4.5 Dimension; else d − b > 2 Beams and Stringers; else Posts and Timbers."""
    b_in, d_in = b / float(INCH_M), d / float(INCH_M)
    if b_in < 4.5 - SIZE_TOLERANCE_IN:
        return DIMENSION
    return BEAMS_AND_STRINGERS if d_in - b_in > 2 + SIZE_TOLERANCE_IN else POSTS_AND_TIMBERS


def column_stability(fc_star: float, fce: float) -> float:
    """NDS 3.7.1: CP for sawn lumber (c = 0.8)."""
    r = fce / fc_star
    k = (1 + r) / (2 * C_SAWN)
    return k - math.sqrt(k * k - r / C_SAWN)


def _mpa(kpa: float) -> float:
    return kpa / 1000


@dataclass
class Capacity:
    dv: DesignValues
    cls: str
    b: float
    d: float
    cf_fb: float
    cf_ft: float
    cf_fc: float

    @property
    def area(self) -> float:
        return self.b * self.d

    @property
    def section_modulus(self) -> float:
        return self.b * self.d * self.d / 6

    @property
    def inertia(self) -> float:
        return self.b * self.d ** 3 / 12

    def fb(self, cd: float) -> float:  # Fb′ = Fb · CD · CM · Ct · CL · CF · Cfu · Ci · Cr, all others 1.0 (§8.2)
        return self.dv.kpa["Fb"] * cd * self.cf_fb

    def fv(self, cd: float) -> float:
        return self.dv.kpa["Fv"] * cd

    def ft(self, cd: float) -> float:
        return self.dv.kpa["Ft"] * cd * self.cf_ft

    def fc_star(self, cd: float) -> float:
        return self.dv.kpa["Fc"] * cd * self.cf_fc

    def fce(self, le: float, dim: float) -> float:
        return 0.822 * self.dv.kpa["Emin"] / (le / dim) ** 2


def _combos(member: Member, kinds: set[str], cases: list[str]):
    """The combinations that apply: every variable load in them is on the member (§7), each snow case alone."""
    for combo in COMBINATIONS:
        types = [t for t, _ in combo.factors]
        if any(t not in kinds for t in types):
            continue
        for case in (cases if S in types else [None]):
            yield combo, case


def _key(t: str, case: str | None) -> tuple[str, str]:
    return (t, case if t == S else "")


class _Best:
    """The governing record per kind of check."""

    def __init__(self) -> None:
        self.records: dict[str, dict[str, Any]] = {}

    def offer(self, record: dict[str, Any]) -> None:
        current = self.records.get(record["check"])
        if current is None or _rank(record["ratio"]) > _rank(current["ratio"]):
            self.records[record["check"]] = record


def _rank(ratio: float | None) -> float:
    return math.inf if ratio is None else ratio


ORDER = ("bending", "shear", "compression", "bending_compression", "tension_bending", "deflection_live", "deflection_total")


class Builder:
    def __init__(self, selection: dict[str, Any], site: SiteView, tables: TableSet) -> None:
        self.selection = selection
        self.site = site
        self.tables = tables
        self.materials = Materials(tables)
        self.used_rows: dict[int, dict[str, Any]] = {}
        self.assumed_grade = False
        self.cl_assumed = False
        self.snow = self._snow()

    def _snow(self) -> Snow | None:
        state, _ = snow_need_state(self.site)
        if state != "ok":
            return None
        snow = self.site.fragment["snow"]  # type: ignore[index]
        theta = self.selection["roof"]["pitch_rad"]
        rafters = [m for m in self.selection["members"] if m["role"] == "PRINCIPAL_RAFTER"]
        if not rafters:
            return None
        start, end = rafters[0]["start_m"], rafters[0]["end_m"]
        half_span = abs(start[1] - end[1])
        return Snow.of(snow["ground_snow_load_kpa"], float(snow["reported"]["value"]), theta, half_span)

    # --- needs --------------------------------------------------------------------------------

    def _need_state(self, need: str) -> tuple[str, str | None]:
        if need == SNOW_NEED:
            return snow_need_state(self.site)
        if need == NO_PURLINS_NEED:
            return "not_checked", NO_PURLINS
        if need in self.materials.missing:
            if need == ROOF_BUILDUP_NEED:
                return "missing", "the weight of the roof build-up"
            if need == FLOOR_BUILDUP_NEED:
                return "missing", "the weight of the floor build-up"
            _, kind, value = need.split(":", 2)
            if value == "None":
                return "missing", "the weight of a member's material"
            return "missing", f"the weight of {species_name(value) if kind == 'species' else value.lower()}"
        return "ok", None

    # --- the build -------------------------------------------------------------------------------

    def build(self) -> tuple[dict[str, Any], tuple[dict[str, str], ...]]:
        try:
            model: FrameModel | None = FrameModel(self.selection, self.materials, self.snow)
        except UnsupportedLayout:
            model = None
        results = []
        for raw in self.selection["sills"]:
            results.append(_not_checked(raw["id"], raw["generation_key"], raw["role"], SILL_REASON))
        if model is None:
            for raw in self.selection["members"]:
                width, depth = raw["actual_width_m"], raw["actual_depth_m"]
                results.append(_not_checked(raw["id"], raw["generation_key"], raw["role"], UNSUPPORTED_LAYOUT)
                               | {"inputs": _inputs(math.dist(raw["start_m"], raw["end_m"]), min(width, depth), max(width, depth), None)})
        else:
            for member in model.members:
                results.append(self._member(model, member))
        results.sort(key=lambda r: r["generation_key"].encode("utf-16-be"))
        payload = {
            "units": {},
            "assurance": "automated-preliminary",
            "summary": _summary(results, self.selection["connection_count"]),
            "members": results,
            "not_checked": [dict(t) for t in NOT_CHECKED_TOPICS],
            "basis": self._basis(model),
            "assumptions": self._assumptions(model),
        }
        payload["members"], payload["calculations"] = _share_calculations(results)
        payload = StructuralChecksPayload.model_validate(payload).model_dump(mode="json")
        # Member rows and calculations leave out what does not apply (absent rather than null), and members whose
        # calculations are identical share one, which keeps the payload within D063's ceilings.
        payload["members"] = [MemberCheckResult.model_validate(r).model_dump(mode="json", exclude_none=True) for r in payload["members"]]
        payload["calculations"] = [MemberCalculation.model_validate(d).model_dump(mode="json", exclude_none=True) for d in payload["calculations"]]
        warnings: tuple[dict[str, str], ...] = ()
        if self.tables.test_values or self._site_test_values():
            warnings = (dict(TEST_VALUES_WARNING),)
        return payload, warnings

    def _site_test_values(self) -> bool:
        fragment = self.site.fragment
        return fragment is not None and any(fragment[k]["source"]["test_values"] for k in ("snow", "elevation"))

    # --- one member -------------------------------------------------------------------------------

    def _member(self, model: FrameModel, m: Member) -> dict[str, Any]:
        """The member's result. One with no calculation echoes its own inputs, so that any change to what the checks
        read of it changes the payload, also when the result itself stays "Missing information" (D061, AC2-04)."""
        result = self._result(model, m)
        if "detail" not in result:
            result["inputs"] = _inputs(m.length, m.b, m.d, m.tributary)
        return result

    def _result(self, model: FrameModel, m: Member) -> dict[str, Any]:
        if m.role == "KNEE_BRACE":
            return _not_checked(m.id, m.key, m.role, BRACE_REASON)
        if m.role not in CHECKED_ROLES:
            return _not_checked(m.id, m.key, m.role, UNSUPPORTED_LAYOUT)
        if not m.species:
            return _not_checked(m.id, m.key, m.role, NO_SPECIES)
        states = [self._need_state(need) for need in sorted(m.needs)]
        not_checked = [text for state, text in states if state == "not_checked"]
        if not_checked:
            return _not_checked(m.id, m.key, m.role, sorted(set(not_checked), key=_REASON_ORDER.index)[0])
        cls = size_class(m.b, m.d)
        if self._out_of_range(model, m):
            return _not_checked(m.id, m.key, m.role, OUT_OF_RANGE)
        missing = [text for state, text in states if state == "missing"]
        dv, grade_assumed, dv_missing = self._design_values(m, cls)
        if dv_missing:
            missing.append(dv_missing)
        if missing:
            ordered = sorted(set(missing), key=lambda t: (0 if t == NO_SITE or t.startswith(NOT_AVAILABLE) else 1 if t.startswith("design") else 2, t))
            return {"member_id": m.id, "generation_key": m.key, "role": m.role, "result": "missing_information", "reason": None,
                    "missing": ordered}
        assert dv is not None
        self.used_rows[dv.index] = dv.row
        self.assumed_grade |= grade_assumed
        if m.role != "POST" and 2 < m.d / m.b:
            self.cl_assumed = True
        capacity = Capacity(dv, cls, m.b, m.d, *self._size_factors(cls, dv, m.d))
        best = _Best()
        if m.role == "POST":
            span = m.length
            self._post(m, capacity, best)
        elif m.role == "PRINCIPAL_RAFTER":
            span = model.roof.half_span
            self._rafter(model, m, capacity, best)
        else:
            span = m.length
            self._bending_member(model, m, capacity, best)
        checks = [best.records[k] for k in ORDER if k in best.records]
        governing = max(checks, key=lambda c: _rank(c["ratio"]))
        over = any(c["ratio"] is None or c["ratio"] > 1.0 for c in checks)
        detail = {
            "span_m": span, "tributary_width_m": m.tributary, "b_m": m.b, "d_m": m.d, "size_class": cls, "grade": dv.grade, "grade_assumed": grade_assumed, "design_value_row": dv.index,
            "factors": _size_factors(capacity) | {"Kcr": KCR[cls]} | self._stability(model, m, capacity),
            "loads": _loads(m),
            "checks": checks,
        }
        return {
            "member_id": m.id, "generation_key": m.key, "role": m.role,
            "result": "over_capacity" if over else "within_estimated_loads",
            "advice": OVER_CAPACITY_ADVICE if over else None,
            "governing": {k: governing[k] for k in ("check", "combination", "snow_case", "ratio")},
            "detail": detail,
        }

    @staticmethod
    def _stability(model: FrameModel, m: Member, cap: Capacity) -> dict[str, float]:
        """Column stability inputs (NDS 3.7.1): ℓe and ℓe/d, and FcE, for posts and rafters."""
        if m.role == "POST":
            return {"le_m": m.length, "FcE_MPa": _mpa(cap.fce(m.length, cap.b))}
        if m.role == "PRINCIPAL_RAFTER":
            le2 = _purlin_spacing(model, m)
            return {"le1_m": m.length, "le2_m": le2, "FcE2_MPa": _mpa(cap.fce(le2, cap.b))}
        return {}

    def _out_of_range(self, model: FrameModel, m: Member) -> bool:
        if m.role != "POST" and m.d / m.b > 4:  # NDS 4.4.1.2 (c)–(e) need edge bracing the model does not show
            return True
        if m.role == "POST":
            return m.length / m.b > 50
        if m.role == "PRINCIPAL_RAFTER":
            return m.length / m.d > 50 or _purlin_spacing(model, m) / m.b > 50
        return False

    def _design_values(self, m: Member, cls: str) -> tuple[DesignValues | None, bool, str | None]:
        rows = self.tables.design_rows(m.species, cls)  # type: ignore[arg-type]
        name = f"{species_name(m.species)}, {SIZE_CLASS_NAMES[cls]}"  # type: ignore[arg-type]
        if not rows:
            return None, False, f"design values for {name}"
        if m.grade is not None:
            row = next((r for r in rows if r.grade == m.grade), None)
            return (row, False, None) if row else (None, False, f"design values for this grade ({m.grade}) of {name}")
        lowest = next((r for r in rows if r.lowest), None)
        return (lowest, True, None) if lowest else (None, False, f"design values for {name} (no lowest grade marked)")

    @staticmethod
    def _size_factors(cls: str, dv: DesignValues, d: float) -> tuple[float, float, float]:
        """NDS 4.3.6: dimension lumber's from its row; timbers' Fb factor (12/d)^(1/9) ≤ 1.0 where d > 12 in."""
        if cls == DIMENSION:
            if dv.cf is None:
                raise ValueError("a dimension-lumber row needs its size factors")
            return dv.cf["Fb"], dv.cf["Ft"], dv.cf["Fc"]
        d_in = d / float(INCH_M)
        return (min(1.0, (12 / d_in) ** (1 / 9)) if d_in > 12 + SIZE_TOLERANCE_IN else 1.0), 1.0, 1.0

    # --- bending members: joists, beams, purlins, ties (§8.3) ---------------------------------------------

    def _bending_member(self, model: FrameModel, m: Member, cap: Capacity, best: _Best) -> None:
        kinds = {t for t, _ in m.span_loads} | {t for t, _ in m.axial}
        cases = _cases(m)
        tie = model.is_tie(m)
        for combo, case in _combos(m, kinds, cases):
            loads = combine((m.span_loads[_key(t, case)], f) for t, f in combo.factors if _key(t, case) in m.span_loads)
            result = solve(m.length, loads)
            fb, fb_adj = result.max_moment / cap.section_modulus, cap.fb(combo.cd)
            best.offer(_bending(combo, case, result.max_moment, fb, cap, fb_adj))
            v = result.max_shear
            best.offer(_shear(combo, case, v, cap))
            if tie:
                t_force = sum(m.axial.get(_key(t, case), 0.0) * f for t, f in combo.factors)
                ft, ft_adj = t_force / cap.area, cap.ft(combo.cd)
                ratio = ft / ft_adj + fb / fb_adj  # NDS Eq. 3.9-1 (Fb* = Fb′: CL = 1.0)
                best.offer({"check": "tension_bending", "combination": combo.name, "snow_case": case, "CD": combo.cd,
                            "demand": {"T_kN": t_force, "M_kNm": result.max_moment},
                            "capacity": {"Ft_adj_MPa": _mpa(ft_adj), "Fb_adj_MPa": _mpa(fb_adj)},
                            "ratio": ratio})
        floor = m.plane == "L1" or m.role == "FLOOR_JOIST"
        ei = cap.dv.kpa["E"] * cap.inertia
        self._deflection(m, cap, best, floor, lambda loads: solve(m.length, loads).deflection(ei), m.length)

    def _deflection(self, m: Member, cap: Capacity, best: _Best, floor: bool, deflect, span: float) -> None:
        """§8.3, D150: live (L, Lr, or 0.7S) against span/360 or /240; Kcr·Δ_D + live against span/240 or /180."""
        live_limit, total_limit = LIMITS["floor" if floor else "roof"]
        kcr = KCR[cap.cls]
        dead = m.span_loads.get((D, ""), SpanLoads())
        lives: list[tuple[str, str | None, str, SpanLoads]] = []
        for t in (L, LR):
            if (t, "") in m.span_loads:
                lives.append((t, None, t, m.span_loads[(t, "")]))
        for case in _cases(m):
            if (S, case) in m.span_loads:
                lives.append((S, case, "0.7S", m.span_loads[(S, case)].scaled(SNOW_SERVICE_FACTOR)))
        for _, case, name, live in lives:
            delta = deflect(live)
            allowed = span / live_limit
            best.offer({"check": "deflection_live", "combination": name, "snow_case": case, "CD": None,
                        "demand": {"deflection_m": delta}, "capacity": {"limit_m": allowed},
                        "ratio": delta / allowed})
            total = deflect(combine(((dead, kcr), (live, 1.0))))
            allowed = span / total_limit
            best.offer({"check": "deflection_total", "combination": f"Kcr·D + {name}", "snow_case": case, "CD": None,
                        "demand": {"deflection_m": total}, "capacity": {"limit_m": allowed},
                        "ratio": total / allowed})
        if not lives:
            total = deflect(dead.scaled(kcr))
            allowed = span / total_limit
            best.offer({"check": "deflection_total", "combination": "Kcr·D", "snow_case": None, "CD": None,
                        "demand": {"deflection_m": total}, "capacity": {"limit_m": allowed},
                        "ratio": total / allowed})

    # --- rafters (§6.1, §8.3; D149) -----------------------------------------------------------------

    def _rafter(self, model: FrameModel, m: Member, cap: Capacity, best: _Best) -> None:
        roof = model.roof
        c = roof.cos
        kinds = {t for t, _ in m.span_loads}
        le1, le2 = m.length, _purlin_spacing(model, m)
        fce1, fce2 = cap.fce(le1, cap.d), cap.fce(le2, cap.b)
        fce = min(fce1, fce2)
        for combo, case in _combos(m, kinds, _cases(m)):
            parts = [(_key(t, case), f) for t, f in combo.factors if _key(t, case) in m.span_loads]
            loads = combine((m.span_loads[k], f) for k, f in parts)
            result = solve(roof.half_span, loads)
            moment = result.max_moment
            fb, fb_adj = moment / cap.section_modulus, cap.fb(combo.cd)
            best.offer(_bending(combo, case, moment, fb, cap, fb_adj))
            best.offer(_shear(combo, case, result.max_shear * c, cap))  # transverse shear at the ends
            n = sum(m.arch[k]["N"] * f for k, f in parts)
            h = sum(m.arch[k]["H"] * f for k, f in parts)
            fc_star = cap.fc_star(combo.cd)
            cp = column_stability(fc_star, fce)
            fc, fc_adj = n / cap.area, fc_star * cp
            ratio = None if fc >= fce1 else (fc / fc_adj) ** 2 + fb / (fb_adj * (1 - fc / fce1))  # NDS Eq. 3.9-3
            best.offer({"check": "bending_compression", "combination": combo.name, "snow_case": case, "CD": combo.cd,
                        "demand": {"M_kNm": moment, "N_kN": n, "H_kN": h},
                        "capacity": {"Fb_adj_MPa": _mpa(fb_adj), "CP": cp, "Fc_adj_MPa": _mpa(fc_adj), "FcE1_MPa": _mpa(fce1)},
                        "ratio": ratio})
        ei = cap.dv.kpa["E"] * cap.inertia

        def deflect(loads: SpanLoads) -> float:  # perpendicular to the rafter, over its length
            sloped = SpanLoads(tuple((a / c, b / c, w * c * c) for a, b, w in loads.uniform), tuple((x / c, p * c) for x, p in loads.points))
            return solve(m.length, sloped).deflection(ei)

        self._deflection(m, cap, best, False, deflect, m.length)

    # --- posts (§8.3) --------------------------------------------------------------------------------

    def _post(self, m: Member, cap: Capacity, best: _Best) -> None:
        kinds = {t for t, _ in m.axial}
        le = m.length  # D133: the story height, Ke = 1.0, both axes
        fce = cap.fce(le, cap.b)
        for combo, case in _combos(m, kinds, _cases(m)):
            p = sum(m.axial[_key(t, case)] * f for t, f in combo.factors if _key(t, case) in m.axial)
            fc_star = cap.fc_star(combo.cd)
            cp = column_stability(fc_star, fce)
            fc, fc_adj = p / cap.area, fc_star * cp
            best.offer({"check": "compression", "combination": combo.name, "snow_case": case, "CD": combo.cd,
                        "demand": {"P_kN": p},
                        "capacity": {"CP": cp, "Fc_adj_MPa": _mpa(fc_adj)},
                        "ratio": fc / fc_adj})

    # --- basis and assumptions ---------------------------------------------------------------------

    def _basis(self, model: FrameModel | None) -> dict[str, Any]:
        snow = self.snow
        snow_basis = None
        if snow is not None:
            unbalanced = None
            if snow.unbalanced:
                unbalanced = {"W2": W2, "gamma_kn_m3": snow.gamma, "hd_m": snow.hd, "surcharge_kpa": snow.surcharge, "extent_m": snow.extent}
            snow_basis = {
                "Ce": CE, "Ct": CT, "Cs": CS, "pg_kpa": snow.pg, "pf_kpa": snow.pf, "ps_kpa": snow.ps, "pm_kpa": snow.pm,
                "unbalanced": unbalanced,
                "unbalanced_note": "applied, wind from either side" if snow.unbalanced else "not required at this slope (outside ½ on 12 to 7 on 12)",
                "cases": [c for c in SNOW_CASE_ORDER if c in snow.cases()],
            }
        site = None
        if self.site.fragment is not None:
            s, e = self.site.fragment["snow"], self.site.fragment["elevation"]
            site = {
                "snow": {k: s[k] for k in ("status", "reason", "standard", "risk_category", "ground_snow_load_kpa", "reported", "source")}
                | {"retrieved_on": self.site.retrieved_on if s["status"] == "found" else None},
                "elevation": {k: e[k] for k in ("status", "reason", "elevation_m", "reported", "source")},
            }
        dead = []
        for need, used in sorted(self.materials.used.items()):
            if "buildup" in used:
                dead.append({"material": f"{used['buildup']} build-up", "kind": "buildup", "value": used["kpa"], "unit": "kPa",
                             "per": used["per"], "source": "table", "cite": used["cite"]})
            else:
                name = used["material"] or "unnamed material"
                dead.append({"material": species_name(name) if "species" in need else name, "kind": "density", "value": used["density_kg_m3"],
                             "unit": "kg/m3", "per": None, "source": used["from"], "cite": used.get("cite")})
        return {
            "standards": list(STANDARDS),
            "method": METHOD,
            "design": "ASD",
            "pitch_rad": self.selection["roof"]["pitch_rad"],
            "eave_overhang_m": self.selection["roof"]["eave_overhang_m"],
            "walls": [_wall_basis(w) for w in self.selection["walls"]],
            "site": site,
            "snow": snow_basis,
            "live_loads": {"floor_kpa": FLOOR_LIVE_KPA, "floor_psf": FLOOR_LIVE_PSF, "roof_kpa": ROOF_LIVE_KPA, "roof_psf": ROOF_LIVE_PSF},
            "tables": [t.identity() | {"source": t.source} for t in (self.tables.design_values, self.tables.dead_loads)],
            "design_value_rows": [_row_basis(i, row) for i, row in sorted(self.used_rows.items())],
            "factors": dict(CONSTANT_FACTORS),
            "dead_loads": dead,
        }

    def _assumptions(self, model: FrameModel | None) -> list[dict[str, str]]:
        out = [dict(a) for a in ASSUMPTIONS]
        if self.assumed_grade:
            out.insert(0, {"code": "LOWEST_GRADE", "message": LOWEST_GRADE_NOTE})
        if self.cl_assumed:
            out.append({"code": "ENDS_HELD_IN_POSITION",
                        "message": "Members deeper than twice their width are assumed held in position at their ends by the floor or roof framing "
                                   "(NDS 4.4.1.2), so CL is 1.0."})
        return out


CONSTANT_FACTORS = {"CM": 1.0, "Ct": 1.0, "CL": 1.0, "Cfu": 1.0, "Ci": 1.0, "Cr": 1.0}  # §8.2, for every member


def _row_basis(index: int, row: dict[str, Any]) -> dict[str, Any]:
    """A design-value row as published, with each value also in MPa (§9.1)."""
    from .tables import PROPERTIES
    from .units import psi_to_kpa

    return {"index": index, **row, "MPa": {k: psi_to_kpa(row[k]["psi"]) / 1000 for k in PROPERTIES}}


def _size_factors(cap: Capacity) -> dict[str, float]:
    """CF where it is not 1.0 (NDS 4.3.6): dimension lumber's from its row, a deep timber's on Fb."""
    return {k: v for k, v in (("CF_Fb", cap.cf_fb), ("CF_Ft", cap.cf_ft), ("CF_Fc", cap.cf_fc)) if v != 1.0}


def _cases(m: Member) -> list[str]:
    present = {case for t, case in (*m.span_loads, *m.axial) if t == S}
    return [c for c in SNOW_CASE_ORDER if c in present]


def _purlin_spacing(model: FrameModel, m: Member) -> float:
    """ℓe2: the largest distance along the slope between the rafter's lateral supports (foot, purlins, peak)."""
    roof = model.roof
    stations = [0.0, *roof.purlin_a[m.slope], roof.half_span]
    return max(b - a for a, b in zip(stations, stations[1:])) / roof.cos


def _bending(combo, case, moment: float, fb: float, cap: Capacity, fb_adj: float) -> dict[str, Any]:
    return {"check": "bending", "combination": combo.name, "snow_case": case, "CD": combo.cd,
            "demand": {"M_kNm": moment}, "capacity": {"Fb_adj_MPa": _mpa(fb_adj)}, "ratio": fb / fb_adj}


def _shear(combo, case, v: float, cap: Capacity) -> dict[str, Any]:
    fv_adj = cap.fv(combo.cd)
    vr = 2 * fv_adj * cap.b * cap.d / 3  # NDS 3.4.2
    return {"check": "shear", "combination": combo.name, "snow_case": case, "CD": combo.cd,
            "demand": {"V_kN": v}, "capacity": {"Fv_adj_MPa": _mpa(fv_adj)}, "ratio": v / vr}


def _loads(m: Member) -> list[dict[str, Any]]:
    out = []
    keys = sorted({*m.span_loads, *m.axial}, key=lambda k: ("D", "L", "Lr", "S").index(k[0]) * 10 + (SNOW_CASE_ORDER.index(k[1]) if k[1] else 0))
    for key in keys:
        uniform: dict[tuple[float, float], float] = {}
        points: dict[float, float] = {}
        loads = m.span_loads.get(key)
        if loads is not None:
            for a, b, w in loads.uniform:
                uniform[(a, b)] = uniform.get((a, b), 0.0) + w
            for x, p in loads.points:
                points[x] = points.get(x, 0.0) + p
        out.append({
            "type": key[0], "snow_case": key[1] or None, "parts": list(m.labels.get(key, [])),
            "uniform": [[a, b, w] for (a, b), w in uniform.items()] or None, "points": [[x, p] for x, p in sorted(points.items())] or None,
            "axial_kN": m.axial.get(key),
        })
    return out


def _share_calculations(results: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Members in order, each checked one pointing at its calculation; identical calculations (canonical bytes) once."""
    index: dict[bytes, int] = {}
    calculations: list[dict[str, Any]] = []
    members = []
    for result in results:
        detail = result.pop("detail", None)
        if detail is not None:
            detail = MemberCalculation.model_validate(detail).model_dump(mode="json", exclude_none=True)
            key = canonical_json(detail)
            if key not in index:
                index[key] = len(calculations)
                calculations.append(detail)
            result["calculation"] = index[key]
        members.append(result)
    return members, calculations


def _wall_basis(wall: dict[str, Any]) -> dict[str, Any]:
    """A Level 1 wall's quantities, which need no density: gross area, layer thicknesses by material, framing volume by material."""
    length = math.dist(wall["start_m"][:2], wall["end_m"][:2])
    return {"generation_key": wall["generation_key"], "length_m": length, "height_m": wall["height_m"],
            "layers": [{"material": layer["species"] or layer["name"], "thickness_m": layer["thickness_m"]} for layer in wall["layers"]],
            "framing": [{"material": f["species"] or f["name"], "volume_m3": f["volume_m3"]} for f in wall["framing"]]}


def _inputs(length: float, b: float, d: float, tributary: float | None) -> dict[str, float]:
    out = {"length_m": length, "b_m": b, "d_m": d}
    if tributary is not None:
        out["tributary_width_m"] = tributary
    return out


def _not_checked(member_id: str, key: str, role: str, reason: str) -> dict[str, Any]:
    return {"member_id": member_id, "generation_key": key, "role": role, "result": "not_checked", "reason": reason}


_REASON_ORDER = [NO_PURLINS, CASE_STUDY, ALASKA, OTHER_STANDARD]


def _summary(results: list[dict[str, Any]], connections: int) -> dict[str, Any]:
    count = {k: sum(1 for r in results if r["result"] == k) for k in ("within_estimated_loads", "over_capacity", "not_checked", "missing_information")}
    checked = count["within_estimated_loads"] + count["over_capacity"]
    text = (f"{checked} members checked: {count['within_estimated_loads']} within estimated loads, {count['over_capacity']} over capacity; "
            f"{count['not_checked']} members and all {connections} connections not checked")
    if count["missing_information"]:
        text = f"{count['missing_information']} members missing information; " + text
    return {"members": len(results), "checked": checked, **count, "connections_not_checked": connections, "text": text}


ASSUMPTIONS = (
    {"code": "SIMPLE_SPANS", "message": "Every bending member is a simple span between its end axes, using the axis length as the span: "
                                        "longer than the clear span, so conservative."},
    {"code": "LOAD_PATH", "message": "Loads travel by the frame's geometry: floor joists to the beams at their ends, purlins to the rafters, beam ends "
                                     "and rafter feet to the posts below, and Level 1 posts to the Level 0 posts."},
    {"code": "BRACES_CARRY_NO_GRAVITY_LOAD", "message": "Knee braces carry no gravity load: beams span post to post, and the braces' own weight "
                                                        "goes to the posts they meet."},
    {"code": "TIED_RAFTER_PAIRS", "message": "Each rafter pair is a three-hinged arch tied by the eave beams across the house, assumed continuous "
                                             "through the post on the middle grid line; the thrust is carried by the tie, not by the posts or braces."},
    {"code": "CONCENTRIC_POSTS", "message": "Posts are loaded concentrically; their unbraced length is the story height in both directions."},
    {"code": "SIZES_AS_MODELED", "message": "Sizes are as modeled (NDS 4.1.5.4): section properties use the design's actual width and depth."},
    {"code": "SNOW_FACTORS", "message": "Assumes a sheltered site and a well-insulated roof that holds its snow (Ce 1.2, Ct 1.2, Cs 1.0)."},
    {"code": "WINTER_WIND", "message": "Assumes the windiest winter conditions the standard maps, for drifting snow (W2 0.65)."},
    {"code": "LIVE_LOADS", "message": "Live loads of 40 psf on every floor area and 20 psf on the roof, not reduced: rooms are not modeled."},
    {"code": "BUILD_UPS", "message": "Roofing, decking, insulation, floorboards, and finishes, which are not modeled, weigh as the dead-load "
                                     "table's roof and floor build-ups."},
    {"code": "WALLS_GROSS_AREA", "message": "Level 1 walls weigh by their gross area, openings not deducted, with their framing pieces counted "
                                            "over the fill."},
    {"code": "OVERHANGS", "message": "The overhangs' loads go to the nearest member: the eave strip to the eave beam, the gable strips to the end "
                                     "rafters and corner posts."},
    {"code": "DRY_SERVICE", "message": "Dry service at normal temperatures: the frame is inside the heated envelope (CM 1.0, Ct 1.0)."},
    {"code": "NO_REPETITIVE_MEMBER_INCREASE", "message": "No repetitive-member increase (Cr 1.0): the floor and roof surfaces are not modeled."},
    {"code": "DEFLECTION_LIMITS", "message": "Deflection limits are the ones commonly used from IBC 2024 Table 1604.3: floors span/360 under live "
                                             "load and span/240 in total; roof members span/240 under snow or roof live load and span/180 in total; "
                                             "snow at 0.7S; total deflection includes creep (Kcr 1.5 for dimension lumber, 2.0 for timbers)."},
    {"code": "SECONDARY_SOURCES", "message": "ASCE 7-22's live loads, combinations, and snow provisions are taken from cited secondary sources "
                                             "until they are confirmed against the standard."},
)

NOT_CHECKED_TOPICS = (
    {"topic": "wind_seismic", "summary": "Wind and earthquake loads are not checked yet.",
     "detail": "Wind and seismic loads, wind uplift, and all lateral design are outside these checks (D133)."},
    {"topic": "connections", "summary": "Connections and the bearing at joints are not checked.",
     "detail": "Every connection, the bearing at joints, and the post splices and sill joints that have no connection record (D054, D059)."},
    {"topic": "foundations", "summary": "Sills, foundations, and the Level 0 walls are not checked.",
     "detail": "Sills bear on the foundation, which is not modeled; the Level 0 walls bear on the sills."},
    {"topic": "knee_braces", "summary": "Knee braces are not checked.",
     "detail": "Knee braces resist wind and other sideways loads, which are not checked yet; they carry no gravity load here."},
    {"topic": "snow_drifts", "summary": "Snow drifts against walls or other roofs, sliding snow, and rain-on-snow are not checked.",
     "detail": "Only the gable roof's balanced, unbalanced, and minimum snow loads are applied; the supported pitches, 3/12 and steeper, "
               "are outside rain-on-snow's low-slope range."},
    {"topic": "overhangs", "summary": "The overhangs as cantilevers and ice dams at the eaves are not checked.",
     "detail": "No rafter tails are modeled; the overhangs' loads are carried to the nearest member."},
    {"topic": "concentrated_and_partial_loads", "summary": "Concentrated loads, floor vibration, partial floor loading, and fire are not checked.",
     "detail": "Concentrated floor and roof live loads, floor vibration, partial (pattern) floor loading, and fire resistance."},
    {"topic": "roof_surface", "summary": "The roof surface itself is not checked.",
     "detail": "The roof decking or common rafters between the principal rafters are not modeled."},
)


def build_structural_checks(selection: dict[str, Any], site: SiteView, tables: TableSet) -> tuple[dict[str, Any], tuple[dict[str, str], ...]]:
    """(payload, warnings) for one selection, the site's derived values, and the tables (§11)."""
    return Builder(selection, site, tables).build()
