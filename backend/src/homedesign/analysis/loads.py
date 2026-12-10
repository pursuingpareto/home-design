"""ASCE 7-22 gravity loads and ASD combinations (ANL-001 §7; D147, D148, D151).

The values come from the secondary sources ANL-001 §3.1 cites, until confirmed against the standard (D155).
All roof loads act on the horizontal projection. Loads are in kPa (kN/m²).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .units import FOOT_M, pcf_to_kn_m3, psf_to_kpa

# Table 4.3-1 (one- and two-family dwellings, "all other areas"; ordinary pitched roofs), not reduced (§7).
FLOOR_LIVE_PSF, ROOF_LIVE_PSF = "40", "20"
FLOOR_LIVE_KPA = psf_to_kpa(FLOOR_LIVE_PSF)
ROOF_LIVE_KPA = psf_to_kpa(ROOF_LIVE_PSF)

# D148: the most conservative factors for a heated house; ps = Cs · 0.7 · Ce · Ct · pg = 1.008 pg.
CE, CT, CS = 1.2, 1.2, 1.0
W2 = 0.65  # D151: the top of ASCE 7-22's winter wind parameter map
MINIMUM_SNOW_SLOPE_DEG = 15.0  # §7.3.3: pm only where θ < 15°
PM_MAX_PSF = "30"  # §7.3.3, Risk Category II
UNBALANCED_MIN_TAN, UNBALANCED_MAX_TAN = 0.5 / 12, 7 / 12  # §7.6.1's slope range, ½ on 12 to 7 on 12
_TAN_TOLERANCE = 1e-12

# Load types and snow cases. Snow cases are never combined with each other (§7).
D, L, LR, S = "D", "L", "Lr", "S"
BALANCED, MINIMUM = "balanced", "minimum"
UNBALANCED_WIND_SOUTH, UNBALANCED_WIND_NORTH = "unbalanced-wind-from-south", "unbalanced-wind-from-north"
SNOW_CASE_ORDER = (BALANCED, UNBALANCED_WIND_SOUTH, UNBALANCED_WIND_NORTH, MINIMUM)


@dataclass(frozen=True)
class Combination:
    name: str
    cd: float  # NDS Table 2.3.2, for the shortest-duration load in the combination
    factors: tuple[tuple[str, float], ...]  # (load type, factor)


# §2.4.1, gravity only, with 0.7 on S (D147).
COMBINATIONS = (
    Combination("D", 0.9, ((D, 1.0),)),
    Combination("D + L", 1.0, ((D, 1.0), (L, 1.0))),
    Combination("D + Lr", 1.25, ((D, 1.0), (LR, 1.0))),
    Combination("D + 0.7S", 1.15, ((D, 1.0), (S, 0.7))),
    Combination("D + 0.75L + 0.75Lr", 1.25, ((D, 1.0), (L, 0.75), (LR, 0.75))),
    Combination("D + 0.75L + 0.75(0.7S)", 1.15, ((D, 1.0), (L, 0.75), (S, 0.75 * 0.7))),
)
SNOW_SERVICE_FACTOR = 0.7  # IBC 2024 Table 1604.3, footnote j: deflection under 0.7S (D150)


@dataclass(frozen=True)
class Snow:
    """The roof snow loads for one ground snow load and pitch (§7)."""

    pg: float  # kPa
    pg_psf: float
    theta: float  # radians
    pf: float
    ps: float
    pm: float | None  # the minimum load, a separate uniform case, only where θ < 15°
    unbalanced: bool
    gamma: float | None = None  # kN/m³
    hd: float | None = None  # m
    surcharge: float | None = None  # kPa, on the leeward side
    extent: float | None = None  # m, horizontal, from the ridge

    @classmethod
    def of(cls, pg_kpa: float, pg_psf: float, theta: float, half_span: float) -> "Snow":
        pf = 0.7 * CE * CT * pg_kpa
        ps = CS * pf
        degrees = math.degrees(theta)
        pm = min(pg_kpa, psf_to_kpa(PM_MAX_PSF)) if degrees < MINIMUM_SNOW_SLOPE_DEG else None
        tan = math.tan(theta)
        unbalanced = UNBALANCED_MIN_TAN - _TAN_TOLERANCE <= tan <= UNBALANCED_MAX_TAN + _TAN_TOLERANCE
        if not unbalanced:
            return cls(pg_kpa, pg_psf, theta, pf, ps, pm, False)
        # §7.6.1 (as read, D151): γ = 0.13 pg + 14 ≤ 30 pcf; hd = 1.5 √(pg^0.74 lu^0.7 W2^1.7 / γ) ft, lu = W (eave to ridge).
        gamma_pcf = min(0.13 * pg_psf + 14, 30.0)
        lu_ft = half_span / float(FOOT_M)
        hd_ft = 1.5 * math.sqrt(pg_psf ** 0.74 * lu_ft ** 0.7 * W2 ** 1.7 / gamma_pcf)
        hd = hd_ft * float(FOOT_M)
        gamma = pcf_to_kn_m3(gamma_pcf)
        slope_run = 1 / tan  # S: run per unit rise
        return cls(pg_kpa, pg_psf, theta, pf, ps, pm, True, gamma, hd, hd * gamma / math.sqrt(slope_run), 8 * hd * math.sqrt(slope_run) / 3)

    def cases(self) -> tuple[str, ...]:
        out = [BALANCED]
        if self.unbalanced:
            out += [UNBALANCED_WIND_SOUTH, UNBALANCED_WIND_NORTH]
        if self.pm is not None:
            out.append(MINIMUM)
        return tuple(out)

    def band(self, case: str, slope: str, lo: float, hi: float, half_span: float) -> float:
        """The snow on a horizontal band [lo, hi] (distances from the slope's eave wall line) per unit length: kN/m."""
        width = hi - lo
        if case == BALANCED:
            return self.ps * width
        if case == MINIMUM:
            assert self.pm is not None
            return self.pm * width
        leeward = (slope == "north") == (case == UNBALANCED_WIND_SOUTH)
        if not leeward:
            return 0.3 * self.ps * width
        assert self.surcharge is not None and self.extent is not None
        start = max(lo, half_span - self.extent)
        return self.ps * width + self.surcharge * max(0.0, hi - start)
