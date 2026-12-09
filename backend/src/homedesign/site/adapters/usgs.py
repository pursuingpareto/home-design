"""The USGS Elevation Point Query Service adapter: the site's elevation (SITE-001 §7.4; D132).

``GET https://epqs.nationalmap.gov/v1/json`` with ``x`` = longitude, ``y`` = latitude, ``wkid=4326``,
``units=Meters``, ``includeDate=false``; no key (USGS's OpenAPI document, version 1.0.0, read 2026-12-09).
``value`` comes back as a string in meters (as a number in feet); some points answer HTTP 200 with a
plain-text body under a JSON content type, which is ``unrecognized_reply``.

Why USGS (D132's rule): ASCE's documented reply does not report the elevation it used, and ASCE's tool
takes elevation from the USGS National Map, which this service queries.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

import httpx2

from ..providers import NO_VALUE, SERVICE_FAILED, UNRECOGNIZED_REPLY, ElevationResult, ProviderIdentity, SitePoint, decimal_text
from ._http import HttpGetter, read_json

log = logging.getLogger("homedesign.site")

URL = "https://epqs.nationalmap.gov/v1/json"
IDENTITY = ProviderIdentity("usgs-epqs", "usgs-epqs-1", False)


class UsgsElevationProvider:
    """``ElevationProvider`` for the USGS Elevation Point Query Service."""

    identity = IDENTITY

    def __init__(self, *, transport: httpx2.BaseTransport | None = None, clock: Callable[[], float] = time.monotonic) -> None:
        self._http = HttpGetter(transport=transport, clock=clock)

    def __repr__(self) -> str:
        return "UsgsElevationProvider()"

    def elevation(self, point: SitePoint, *, deadline: float) -> ElevationResult:
        params = {
            "x": repr(float(point.longitude)),
            "y": repr(float(point.latitude)),
            "wkid": "4326",
            "units": "Meters",
            "includeDate": "false",
        }
        reply = self._http.get(URL, params, deadline=deadline)
        if reply.status is None:
            log.warning("USGS elevation lookup failed: %s.", reply.failure)
            return ElevationResult.missing(SERVICE_FAILED, IDENTITY)
        if reply.status != 200:
            log.warning("USGS elevation lookup failed: HTTP %s.", reply.status)
            return ElevationResult.missing(SERVICE_FAILED, IDENTITY)
        reason, reported = read_elevation_reply(read_json(reply.content))
        if reported is None:
            if reason == UNRECOGNIZED_REPLY:
                log.warning("USGS elevation reply was not recognized.")
            return ElevationResult.missing(reason, IDENTITY)
        return ElevationResult.found(reported, IDENTITY)


def read_elevation_reply(data: object) -> tuple[str | None, str | None]:
    """``(reason, reported)``: the reported text when ``value`` is a finite number (as text or a number)."""
    if not isinstance(data, dict) or "value" not in data:
        return UNRECOGNIZED_REPLY, None
    value = data["value"]
    if value is None:
        return NO_VALUE, None
    if not isinstance(value, str):  # a JSON number is kept as its text (``Number``)
        return UNRECOGNIZED_REPLY, None
    text = str.__str__(value)
    if not text.strip():
        return NO_VALUE, None
    if decimal_text(text) is None:
        return UNRECOGNIZED_REPLY, None
    return None, text
