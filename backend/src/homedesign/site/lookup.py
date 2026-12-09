"""The one site-load lookup (SITE-001 §6.1, §7; D132, D143, D145).

``SiteLookup.lookup`` decides, per result, whether to look it up again (D143), counts the lookup against
the limit when a configured provider will be asked (D145), and asks the providers in parallel, each
within its deadline. It never raises for a provider failure: a failure is a ``not_available`` result
(§7.3). It runs outside any transaction; ``project`` stores what it returns.

It also parses the set route's body (§6.1) and reports the status route's body (§6.5).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from typing import Any

from homedesign.model import codes
from homedesign.model.codes import Stage
from homedesign.model.paths import render
from homedesign.model.validation import ValidationResult, _Collector

from .inputs import SiteInputs
from .limits import LookupLimiter
from .providers import (
    FOUND,
    NONE_IDENTITY,
    NOT_AVAILABLE,
    RISK_CATEGORY,
    SERVICE_FAILED,
    STANDARD,
    UNSUPPORTED,
    ElevationProvider,
    ElevationResult,
    SitePoint,
    SnowLoadProvider,
    SnowResult,
)

log = logging.getLogger("homedesign.site")

DEADLINE_S = 20.0  # §7.6: each provider has 20 s from the start of the lookup; the two run in parallel
RESULTS = ("snow", "elevation")
PROVIDER_NAMES = {  # the names the disclosure shows (§6.5, §11)
    "asce-hazard-tool": "ASCE Hazard Tool",
    "usgs-epqs": "USGS Elevation Point Query Service",
    "standin": "Test stand-in",
}


@dataclass(frozen=True)
class LookupOutcome:
    inputs: SiteInputs
    looked_up: tuple[str, ...]  # the results obtained anew rather than reused, in RESULTS order
    called: bool  # a configured provider was asked (the lookup counted against the limit)
    duration_s: float


class SiteLookup:
    def __init__(
        self,
        snow: SnowLoadProvider,
        elevation: ElevationProvider,
        limiter: LookupLimiter,
        *,
        clock: Callable[[], float] = time.monotonic,
        deadline_s: float = DEADLINE_S,
        lookups_per_hour: int | None = None,
    ) -> None:
        self.snow = snow
        self.elevation = elevation
        self.limiter = limiter
        self._clock = clock
        self._deadline_s = deadline_s
        self.lookups_per_hour = lookups_per_hour

    def lookup(
        self,
        point: SitePoint,
        previous: tuple[SitePoint, SiteInputs] | None,
        *,
        actor_id: str,
        retrieved_at: str,
    ) -> LookupOutcome:
        """The results for ``point``: reused from ``previous`` where D143 allows, looked up otherwise.

        Raises ``LookupLimited`` (before any provider is asked) when a configured provider would be asked
        and the actor's limit is reached (D145).
        """
        started = self._clock()
        reuse = _reusable(point, previous)
        wanted = tuple(key for key in RESULTS if key not in reuse)
        called = any(self._provider(key).identity != NONE_IDENTITY for key in wanted)
        if called:
            self.limiter.acquire(actor_id)
        deadline = started + self._deadline_s
        fresh = self._ask(wanted, point, deadline)
        results = {key: reuse[key] if key in reuse else replace(fresh[key], retrieved_at=retrieved_at) for key in RESULTS}
        inputs = SiteInputs(results["snow"], results["elevation"])
        return LookupOutcome(inputs, wanted, called, self._clock() - started)

    def status(self) -> dict[str, Any]:
        """``GET /api/v1/site-lookup`` (§6.5): what the disclosure names; nothing about the token, ever."""
        snow = _provider_status(self.snow.identity) | {"standard": STANDARD, "risk_category": RISK_CATEGORY}
        return {"snow": snow, "elevation": _provider_status(self.elevation.identity), "lookups_per_hour": self.lookups_per_hour}

    # --- internals ---

    def _provider(self, key: str) -> Any:
        return self.snow if key == "snow" else self.elevation

    def _ask(self, wanted: tuple[str, ...], point: SitePoint, deadline: float) -> dict[str, Any]:
        if not wanted:
            return {}
        if len(wanted) == 1:
            return {wanted[0]: self._ask_one(wanted[0], point, deadline)}
        with ThreadPoolExecutor(max_workers=len(wanted), thread_name_prefix="site-lookup") as pool:
            futures = {key: pool.submit(self._ask_one, key, point, deadline) for key in wanted}
            return {key: future.result() for key, future in futures.items()}

    def _ask_one(self, key: str, point: SitePoint, deadline: float) -> SnowResult | ElevationResult:
        provider = self._provider(key)
        expected = SnowResult if key == "snow" else ElevationResult
        try:
            result = provider.ground_snow_load(point, deadline=deadline) if key == "snow" else provider.elevation(point, deadline=deadline)
            if not isinstance(result, expected):
                raise TypeError("The provider returned the wrong type.")
            return result
        except Exception as exc:  # noqa: BLE001 - lookups never raise for provider failures (§7.1)
            # The class only: an exception's text may quote the URL, the coordinates, or the token (§9).
            log.warning("Site %s lookup failed: %s.", key, type(exc).__name__)
            if key == "snow":
                return SnowResult.missing(NOT_AVAILABLE, SERVICE_FAILED, provider.identity)
            return ElevationResult.missing(SERVICE_FAILED, provider.identity)


def _reusable(point: SitePoint, previous: tuple[SitePoint, SiteInputs] | None) -> dict[str, Any]:
    """D143: a ``found`` or ``unsupported`` result for the same point is reused; anything else is looked up."""
    if previous is None:
        return {}
    old_point, old = previous
    if (float(old_point.latitude), float(old_point.longitude)) != (float(point.latitude), float(point.longitude)):
        return {}
    return {key: result for key, result in (("snow", old.snow), ("elevation", old.elevation)) if result.status in (FOUND, UNSUPPORTED)}


def _provider_status(identity: Any) -> dict[str, Any]:
    if identity == NONE_IDENTITY:
        return {"available": False, "provider": None, "provider_name": None, "test_values": False}
    return {"available": True, "provider": identity.provider, "provider_name": PROVIDER_NAMES.get(identity.provider), "test_values": identity.test_values}


# --- the set route's body (§6.1, §6.4) --------------------------------------------------------------------

BODY_KEYS = (("latitude", 90), ("longitude", 180))


def parse_site_body(value: Any) -> tuple[SitePoint | None, ValidationResult | None]:
    """``{latitude, longitude}``, both required JSON numbers, no other keys; then the ranges.

    The strict parser has already refused ``NaN`` and ``Infinity`` (API-001 §5). A value out of range is
    echoed to its sender only, in the 422's detail.
    """
    out = _Collector()
    if not isinstance(value, dict):
        out.add("", codes.WRONG_TYPE, "The body must be an object.")
        return None, out.result(Stage.SYNTACTIC)
    for key in value:
        if key not in ("latitude", "longitude"):
            out.add(render([key]), codes.UNKNOWN_FIELD, "Unknown field.")
    for key, _ in BODY_KEYS:
        if key not in value:
            out.add(key, codes.MISSING_FIELD, "Field is required.")
        elif isinstance(value[key], bool) or not isinstance(value[key], (int, float)):
            out.add(key, codes.WRONG_TYPE, "Expected a number.", value[key])
    if (result := out.result(Stage.SYNTACTIC)) is not None:
        return None, result
    for key, bound in BODY_KEYS:
        if not -bound <= value[key] <= bound:
            out.add(key, codes.OUT_OF_RANGE, f"Must be between -{bound} and {bound}.", value[key])
    if (result := out.result(Stage.GEOMETRIC)) is not None:
        return None, result
    return SitePoint(float(value["latitude"]), float(value["longitude"])), None
