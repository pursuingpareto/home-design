"""What analyses read: ``SiteInputs`` and its fingerprint fragment (SITE-001 §8; D131).

``SiteInputs`` has no field that can hold a coordinate: only the stored results. Its fragment is what an
artifact adds to its fingerprint's external inputs (artifacts.md §2.3): each result's status, reason,
value, reported text, standard, risk category, and source; never ``retrieved_at`` or ``set_at``, so a
repeated lookup that returns the same values stales nothing, and never the coordinates.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .providers import ElevationResult, SnowResult


@dataclass(frozen=True)
class SiteInputs:
    snow: SnowResult
    elevation: ElevationResult

    @classmethod
    def from_lookup(cls, lookup: dict[str, Any]) -> "SiteInputs":
        """From the stored ``lookup`` JSON (``{snow, elevation}``, §5)."""
        return cls(SnowResult.from_dict(lookup["snow"]), ElevationResult.from_dict(lookup["elevation"]))

    def to_lookup(self) -> dict[str, Any]:
        return {"snow": self.snow.to_dict(), "elevation": self.elevation.to_dict()}

    def fingerprint_fragment(self) -> dict[str, Any]:
        return {"site": {key: _without_time(value) for key, value in self.to_lookup().items()}}


NO_SITE_FRAGMENT: dict[str, Any] = {"site": None}


def fingerprint_fragment(inputs: SiteInputs | None) -> dict[str, Any]:
    """``{"site": null}`` with no site; otherwise the results without their timestamps (§8.2)."""
    return dict(NO_SITE_FRAGMENT) if inputs is None else inputs.fingerprint_fragment()


def _without_time(result: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in result.items() if key != "retrieved_at"}
