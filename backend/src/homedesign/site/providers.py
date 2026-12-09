"""The site lookup's types and provider interfaces (SITE-001 §7.1, §7.3; analysis.md §2).

Only the adapters know a service (AGENTS.md principle 5): the rest of ``site``, ``project``, and the
analyses see these types only. ``SitePoint`` is the only type that holds coordinates, and its ``repr``
shows neither (§9). Results never hold the exception's text, a URL, or a reply body.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any, Protocol

STANDARD = "ASCE/SEI 7-22"  # D130
RISK_CATEGORY = 2  # a single-family house: ASCE 7-22 Table 1.5-1, Risk Category II (§3.2)

FOUND, UNSUPPORTED, NOT_AVAILABLE = "found", "unsupported", "not_available"
STATUSES = (FOUND, UNSUPPORTED, NOT_AVAILABLE)

# §7.3: the reasons a result is not a value.
CASE_STUDY = "case_study"
ALASKA_LOCAL_VALUES = "alaska_local_values"
NOT_CONFIGURED = "not_configured"
SERVICE_FAILED = "service_failed"
LIMIT_AT_SERVICE = "limit_at_service"
NO_VALUE = "no_value"
UNRECOGNIZED_REPLY = "unrecognized_reply"
SNOW_REASONS = {
    UNSUPPORTED: (CASE_STUDY, ALASKA_LOCAL_VALUES),
    NOT_AVAILABLE: (NOT_CONFIGURED, SERVICE_FAILED, LIMIT_AT_SERVICE, NO_VALUE, UNRECOGNIZED_REPLY),
}
ELEVATION_REASONS = {NOT_AVAILABLE: (NOT_CONFIGURED, SERVICE_FAILED, NO_VALUE, UNRECOGNIZED_REPLY)}

# 1 lbf = 4.4482216152605 N exactly, 1 ft² = 0.09290304 m² exactly (§7.2).
_LBF_N = Fraction("4.4482216152605")
_FT2_M2 = Fraction("0.09290304")


def psf_to_kpa(text: str) -> float:
    """The exact quotient, rounded once to the nearest double (§7.2): deterministic.

    ``Fraction`` keeps the quotient exact (a decimal quotient by 0.09290304 does not terminate), and
    ``float(Fraction)`` rounds it correctly. "50" gives 2.3940129490167923.
    """
    value = decimal_text(text)
    if value is None:
        raise ValueError("A load must be a finite number.")
    return float(Fraction(value) * _LBF_N / _FT2_M2 / 1000)


def decimal_text(text: str) -> Decimal | None:
    """A finite decimal number written as text, or ``None`` (``"N/A"``, ``"NaN"``, ``"Infinity"``)."""
    try:
        value = Decimal(text.strip())
    except (InvalidOperation, ValueError):
        return None
    return value if value.is_finite() else None


@dataclass(frozen=True)
class SitePoint:
    """The only type that holds coordinates (§7.1). Its ``repr`` shows neither (§9)."""

    latitude: float = field(repr=False)
    longitude: float = field(repr=False)

    def __post_init__(self) -> None:
        for value in (self.latitude, self.longitude):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("Coordinates must be finite numbers.")
        if not (-90 <= self.latitude <= 90 and -180 <= self.longitude <= 180):
            raise ValueError("Coordinates are out of range.")


@dataclass(frozen=True)
class ProviderIdentity:
    provider: str  # "asce-hazard-tool", "usgs-epqs", "standin", "none"
    version: str  # "asce-7-22-rc2-1", "usgs-epqs-1", "standin-1", "none"
    test_values: bool

    def to_dict(self) -> dict[str, Any]:
        return {"provider": self.provider, "version": self.version, "test_values": self.test_values}

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "ProviderIdentity":
        return cls(value["provider"], value["version"], value["test_values"])


NONE_IDENTITY = ProviderIdentity("none", "none", False)


@dataclass(frozen=True)
class Reported:
    """The value exactly as the service gave it, as text, and its unit (kept for the detailed view)."""

    value: str
    unit: str  # "psf" | "m"

    def to_dict(self) -> dict[str, Any]:
        return {"value": self.value, "unit": self.unit}


@dataclass(frozen=True)
class SnowResult:
    """ASCE 7-22's ground snow load for Risk Category II, or why there is none (§7.3)."""

    status: str
    reason: str | None
    source: ProviderIdentity
    ground_snow_load_kpa: float | None = None
    reported: Reported | None = None
    standard: str = STANDARD
    risk_category: int = RISK_CATEGORY
    retrieved_at: str | None = None  # set by the lookup; never in the fingerprint (§8.2)

    def __post_init__(self) -> None:
        _check(self.status, self.reason, SNOW_REASONS, self.ground_snow_load_kpa, self.reported)

    @classmethod
    def found(cls, reported: str, source: ProviderIdentity) -> "SnowResult":
        return cls(FOUND, None, source, psf_to_kpa(reported), Reported(reported, "psf"))

    @classmethod
    def missing(cls, status: str, reason: str, source: ProviderIdentity) -> "SnowResult":
        return cls(status, reason, source)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status, "reason": self.reason, "standard": self.standard, "risk_category": self.risk_category,
            "ground_snow_load_kpa": self.ground_snow_load_kpa, "reported": self.reported.to_dict() if self.reported else None,
            "source": self.source.to_dict(), "retrieved_at": self.retrieved_at,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "SnowResult":
        reported = value["reported"]
        return cls(value["status"], value["reason"], ProviderIdentity.from_dict(value["source"]), value["ground_snow_load_kpa"],
                   Reported(**reported) if reported else None, value["standard"], value["risk_category"], value["retrieved_at"])


@dataclass(frozen=True)
class ElevationResult:
    """The site's elevation in meters, or why there is none (§7.3). Shown and recorded, not used in loads."""

    status: str
    reason: str | None
    source: ProviderIdentity
    elevation_m: float | None = None
    reported: Reported | None = None
    retrieved_at: str | None = None

    def __post_init__(self) -> None:
        _check(self.status, self.reason, ELEVATION_REASONS, self.elevation_m, self.reported)

    @classmethod
    def found(cls, reported: str, source: ProviderIdentity) -> "ElevationResult":
        value = decimal_text(reported)
        if value is None:
            raise ValueError("An elevation must be a finite number.")
        return cls(FOUND, None, source, float(value), Reported(reported, "m"))

    @classmethod
    def missing(cls, reason: str, source: ProviderIdentity) -> "ElevationResult":
        return cls(NOT_AVAILABLE, reason, source)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status, "reason": self.reason, "elevation_m": self.elevation_m,
            "reported": self.reported.to_dict() if self.reported else None, "source": self.source.to_dict(),
            "retrieved_at": self.retrieved_at,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "ElevationResult":
        reported = value["reported"]
        return cls(value["status"], value["reason"], ProviderIdentity.from_dict(value["source"]), value["elevation_m"],
                   Reported(**reported) if reported else None, value["retrieved_at"])


def _check(status: str, reason: str | None, reasons: dict[str, tuple[str, ...]], value: float | None, reported: Reported | None) -> None:
    if status == FOUND:
        if reason is not None or value is None or reported is None or not math.isfinite(value):
            raise ValueError("A found result has a finite value, its reported text, and no reason.")
    elif status in reasons:
        if reason not in reasons[status] or value is not None or reported is not None:
            raise ValueError(f"A {status} result has one of {reasons[status]} and no value.")
    else:
        raise ValueError(f"Unknown status {status!r}.")


class SnowLoadProvider(Protocol):
    identity: ProviderIdentity

    def ground_snow_load(self, point: SitePoint, *, deadline: float) -> SnowResult:
        """By ``deadline`` (absolute, ``time.monotonic``). Never raises for a service failure (§7.1)."""
        ...


class ElevationProvider(Protocol):
    identity: ProviderIdentity

    def elevation(self, point: SitePoint, *, deadline: float) -> ElevationResult:
        """By ``deadline`` (absolute, ``time.monotonic``). Never raises for a service failure (§7.1)."""
        ...


class NoSnowProvider:
    """``HOMEDESIGN_SITE_SNOW=none``: no call, ``not_available`` / ``not_configured`` (§7.6)."""

    identity = NONE_IDENTITY

    def ground_snow_load(self, point: SitePoint, *, deadline: float) -> SnowResult:
        return SnowResult.missing(NOT_AVAILABLE, NOT_CONFIGURED, self.identity)


class NoElevationProvider:
    """``HOMEDESIGN_SITE_ELEVATION=none``: no call, ``not_available`` / ``not_configured`` (§7.6)."""

    identity = NONE_IDENTITY

    def elevation(self, point: SitePoint, *, deadline: float) -> ElevationResult:
        return ElevationResult.missing(NOT_CONFIGURED, self.identity)
