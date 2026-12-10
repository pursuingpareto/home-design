"""Exact unit conversions (ANL-001 §9.1, §14; D026).

Each conversion is computed exactly, as a fraction, and rounded once to the nearest double, as SITE-001
converts psf (analysis.md §2.4): 1 lbf = 4.4482216152605 N, 1 in = 0.0254 m, 1 ft = 0.3048 m exactly.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

LBF_N = Fraction("4.4482216152605")
INCH_M = Fraction("0.0254")
FOOT_M = Fraction("0.3048")
G = 9.80665  # standard gravity, m/s² (exact by definition)


def exact(value: str | int | float) -> Fraction:
    """A published number as an exact fraction: text and integers as written, a double's shortest repr."""
    if isinstance(value, bool):
        raise TypeError("a number, not a boolean")
    if isinstance(value, float):
        return Fraction(Decimal(repr(value)))
    return Fraction(Decimal(str(value)))


def psf_to_kpa(value: str | int | float) -> float:
    """Pounds per square foot to kPa (kN/m²)."""
    return float(exact(value) * LBF_N / (FOOT_M * FOOT_M) / 1000)


def psi_to_kpa(value: str | int | float) -> float:
    """Pounds per square inch to kPa. Stresses are carried in kPa (kN/m²) and reported in MPa."""
    return float(exact(value) * LBF_N / (INCH_M * INCH_M) / 1000)


def pcf_to_kn_m3(value: str | int | float) -> float:
    """Pounds per cubic foot (a unit weight) to kN/m³."""
    return float(exact(value) * LBF_N / (FOOT_M * FOOT_M * FOOT_M) / 1000)


def kn_m3_from_density(kg_m3: float) -> float:
    """Unit weight (kN/m³) of a material of this density (kg/m³) under standard gravity."""
    return kg_m3 * G / 1000


PSF_KPA = psf_to_kpa(1)  # 0.04788025898033584
PSI_MPA = float(LBF_N / (INCH_M * INCH_M) / 1_000_000)  # 0.006894757293168362
