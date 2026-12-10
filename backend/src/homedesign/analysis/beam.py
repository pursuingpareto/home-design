"""A simple span under vertical (transverse) loads: reactions, moments, and deflections (ANL-001 §6.1, §8.3).

Loads are uniform segments ``(a, b, w)`` (kN/m over ``a ≤ x ≤ b``) and point loads ``(x, P)`` (kN). The bending
moment is a piecewise quadratic, so its maximum is found exactly: at a support, a point load, a segment end,
or where the shear is zero. Deflection is the elastic curve of that moment, integrated exactly, evaluated at
101 evenly spaced points and the largest taken (§8.3).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

DEFLECTION_POINTS = 101


@dataclass(frozen=True)
class SpanLoads:
    uniform: tuple[tuple[float, float, float], ...] = ()  # (a, b, w)
    points: tuple[tuple[float, float], ...] = ()  # (x, P)

    def scaled(self, factor: float) -> "SpanLoads":
        return SpanLoads(tuple((a, b, w * factor) for a, b, w in self.uniform), tuple((x, p * factor) for x, p in self.points))

    def __add__(self, other: "SpanLoads") -> "SpanLoads":
        return SpanLoads(self.uniform + other.uniform, self.points + other.points)

    @property
    def total(self) -> float:
        return sum(w * (b - a) for a, b, w in self.uniform) + sum(p for _, p in self.points)

    @property
    def empty(self) -> bool:
        return not self.uniform and not self.points


def combine(parts: Iterable[tuple[SpanLoads, float]]) -> SpanLoads:
    out = SpanLoads()
    for loads, factor in parts:
        if factor != 0:
            out = out + loads.scaled(factor)
    return out


@dataclass(frozen=True)
class SpanResult:
    span: float
    left: float  # reaction at x = 0
    right: float  # reaction at x = span
    max_moment: float
    max_moment_at: float
    _pieces: tuple = field(repr=False, default=())

    @property
    def max_shear(self) -> float:
        return max(abs(self.left), abs(self.right))

    def moment(self, x: float) -> float:
        for lo, hi, (c0, c1, c2) in self._pieces:
            if lo <= x <= hi:
                return c0 + c1 * x + c2 * x * x
        raise ValueError("outside the span")

    def deflection(self, ei: float) -> float:
        """The largest deflection (positive downward) at 101 evenly spaced points, for flexural rigidity ``ei``."""
        span = self.span
        whole = self._double_integral(span)
        return max((x / span) * whole - self._double_integral(x) for x in (span * i / (DEFLECTION_POINTS - 1) for i in range(DEFLECTION_POINTS))) / ei

    def _double_integral(self, x: float) -> float:
        """∫₀ˣ (x − t) M(t) dt, exactly for the piecewise quadratic M."""
        total = 0.0
        for lo, hi, (c0, c1, c2) in self._pieces:
            if lo >= x:
                break
            top = min(hi, x)
            # (x − t)(c0 + c1 t + c2 t²) = x c0 + (x c1 − c0) t + (x c2 − c1) t² − c2 t³
            k = (x * c0, x * c1 - c0, x * c2 - c1, -c2)
            total += sum(coef * (top ** (n + 1) - lo ** (n + 1)) / (n + 1) for n, coef in enumerate(k))
        return total


def solve(span: float, loads: SpanLoads) -> SpanResult:
    if span <= 0:
        raise ValueError("a span must be positive")
    uniform = [(max(0.0, a), min(span, b), w) for a, b, w in loads.uniform if min(span, b) > max(0.0, a)]
    points = [(min(max(0.0, x), span), p) for x, p in loads.points]
    right = (sum(w * (b - a) * (a + b) / 2 for a, b, w in uniform) + sum(p * x for x, p in points)) / span
    left = sum(w * (b - a) for a, b, w in uniform) + sum(p for _, p in points) - right
    cuts = sorted({0.0, span, *(x for x, _ in points), *(a for a, _, _ in uniform), *(b for _, b, _ in uniform)})
    pieces = []
    for lo, hi in zip(cuts, cuts[1:]):
        if hi <= lo:
            continue
        mid = (lo + hi) / 2
        c0, c1, c2 = 0.0, left, 0.0  # M(t) = left·t − Σ loads to the left of t
        for x, p in points:
            if x < mid:
                c0, c1 = c0 + p * x, c1 - p
        for a, b, w in uniform:
            if b <= lo:  # wholly to the left: its resultant w(b − a) at (a + b)/2
                c0, c1 = c0 + w * (b - a) * (a + b) / 2, c1 - w * (b - a)
            elif a <= lo and b >= hi:  # covers the piece: w (t − a)² / 2
                c0, c1, c2 = c0 - w * a * a / 2, c1 + w * a, c2 - w / 2
        pieces.append((lo, hi, (c0, c1, c2)))
    best_x, best = 0.0, 0.0
    for lo, hi, (c0, c1, c2) in pieces:
        candidates = [lo, hi]
        if c2 != 0:
            zero_shear = -c1 / (2 * c2)
            if lo < zero_shear < hi:
                candidates.append(zero_shear)
        for x in candidates:
            m = c0 + c1 * x + c2 * x * x
            if m > best:
                best_x, best = x, m
    return SpanResult(span, left, right, best, best_x, tuple(pieces))
