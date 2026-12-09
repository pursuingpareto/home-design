"""The ASCE Hazard Tool adapter: ASCE 7-22's ground snow load for Risk Category II (SITE-001 §7.2; D132, D144).

``GET https://api-hazard.asce.org/v1/snow`` with ``lat``, ``lon``, ``standardsVersion=7-22``, ``riskLevel=2``,
and the key in ``token`` (ASCE's OpenAPI document, version 1.0.0, read 2026-12-09). The request is fixed:
a change of edition or risk category is a new adapter version.

The reply is read as ASCE's sample shows it: ``snow.snowResults`` as ``{key, value}`` pairs, values as
strings or numbers. Only ``riskCategory2`` and the documented Alaska and case-study markers are read;
everything else, ``requestInfo`` included (it echoes the URL with the coordinates and the token), is
discarded unread. D144: only a positive number is a load.

Built and tested against replies written from ASCE's documentation; untried against the live API until
the product owner holds the license (§15).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

import httpx2

from ..providers import (
    ALASKA_LOCAL_VALUES,
    CASE_STUDY,
    LIMIT_AT_SERVICE,
    NO_VALUE,
    NOT_AVAILABLE,
    SERVICE_FAILED,
    UNRECOGNIZED_REPLY,
    UNSUPPORTED,
    ProviderIdentity,
    SitePoint,
    SnowResult,
    decimal_text,
)
from ._http import HttpGetter, read_json

log = logging.getLogger("homedesign.site")

URL = "https://api-hazard.asce.org/v1/snow"
IDENTITY = ProviderIdentity("asce-hazard-tool", "asce-7-22-rc2-1", False)
STANDARDS_VERSION = "7-22"  # D130
RISK_LEVEL = "2"  # Risk Category II (§3.2)
VALUE_KEY = "riskCategory2"


class AsceSnowProvider:
    """``SnowLoadProvider`` for the ASCE Hazard Tool API. The token is never logged or shown."""

    identity = IDENTITY

    def __init__(self, *, token: str, transport: httpx2.BaseTransport | None = None, clock: Callable[[], float] = time.monotonic) -> None:
        if not token:
            raise ValueError("The ASCE Hazard Tool needs a token.")
        self._token = token
        self._http = HttpGetter(transport=transport, clock=clock)

    def __repr__(self) -> str:
        return "AsceSnowProvider()"

    def ground_snow_load(self, point: SitePoint, *, deadline: float) -> SnowResult:
        params = {
            "lat": repr(float(point.latitude)),  # the doubles as sent, shortest round-trip text
            "lon": repr(float(point.longitude)),
            "standardsVersion": STANDARDS_VERSION,
            "riskLevel": RISK_LEVEL,
            "token": self._token,
        }
        reply = self._http.get(URL, params, deadline=deadline)
        if reply.status is None:
            log.warning("ASCE Hazard Tool lookup failed: %s.", reply.failure)
            return SnowResult.missing(NOT_AVAILABLE, SERVICE_FAILED, IDENTITY)
        if reply.status == 429:
            log.warning("ASCE Hazard Tool lookup refused: HTTP 429 (the monthly allowance or the request rate is used up).")
            return SnowResult.missing(NOT_AVAILABLE, LIMIT_AT_SERVICE, IDENTITY)
        if reply.status in (401, 403):
            log.warning("ASCE Hazard Tool refused the token: HTTP %s. Check HOMEDESIGN_SITE_ASCE_TOKEN.", reply.status)
            return SnowResult.missing(NOT_AVAILABLE, SERVICE_FAILED, IDENTITY)
        if reply.status != 200:
            log.warning("ASCE Hazard Tool lookup failed: HTTP %s.", reply.status)
            return SnowResult.missing(NOT_AVAILABLE, SERVICE_FAILED, IDENTITY)
        status, reason, reported = read_snow_reply(read_json(reply.content))
        if status == NOT_AVAILABLE and reason == UNRECOGNIZED_REPLY:
            log.warning("ASCE Hazard Tool reply was not recognized.")
        if reported is not None:
            return SnowResult.found(reported, IDENTITY)
        return SnowResult.missing(status, reason, IDENTITY)


def read_snow_reply(data: Any) -> tuple[str, str | None, str | None]:
    """``(status, reason, reported)`` for a parsed reply (``None`` when the body is not JSON); D144."""
    snow = data.get("snow") if isinstance(data, dict) else None
    if not isinstance(snow, dict):
        return NOT_AVAILABLE, UNRECOGNIZED_REPLY, None
    if _says_case_study(snow):
        return UNSUPPORTED, CASE_STUDY, None
    results = snow.get("snowResults")
    pairs = _pairs(results)
    if _is_alaska(snow, pairs or {}):
        return UNSUPPORTED, ALASKA_LOCAL_VALUES, None
    if snow.get("noSnowFeatures") is True:
        return NOT_AVAILABLE, NO_VALUE, None
    if pairs is None:
        return NOT_AVAILABLE, UNRECOGNIZED_REPLY, None
    value = pairs.get(VALUE_KEY)
    if value is None:  # missing, or null
        return NOT_AVAILABLE, NO_VALUE, None
    if not isinstance(value, str):  # Number is a str: a JSON number keeps its text; anything else is a shape
        return NOT_AVAILABLE, UNRECOGNIZED_REPLY, None
    text = str.__str__(value)
    if not text.strip():
        return NOT_AVAILABLE, NO_VALUE, None
    number = decimal_text(text)
    if number is None:
        return NOT_AVAILABLE, UNRECOGNIZED_REPLY, None
    if number <= 0:  # 0 may mean "N/A" (ASCE's documentation); unknown is never 0 (D075)
        return NOT_AVAILABLE, NO_VALUE, None
    return "found", None, text


def _pairs(results: Any) -> dict[str, Any] | None:
    """``snowResults`` as a dict, or ``None`` if it is not a list of ``{key, value}`` objects."""
    if not isinstance(results, list):
        return None
    pairs: dict[str, Any] = {}
    for item in results:
        if not (isinstance(item, dict) and isinstance(item.get("key"), str)):
            return None
        pairs[str.__str__(item["key"])] = item.get("value")
    return pairs


def _strings(value: Any):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from _strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from _strings(child)


def _keys(value: Any):
    if isinstance(value, dict):
        for key, child in value.items():
            yield key
            yield from _keys(child)
    elif isinstance(value, list):
        for child in value:
            yield from _keys(child)


def _says_case_study(snow: dict[str, Any]) -> bool:
    """D144: "Case Study", in any letter case, as any snow value or note."""
    return any("case study" in text.casefold() for text in _strings(snow))


def _is_alaska(snow: dict[str, Any], pairs: dict[str, Any]) -> bool:
    """D144: ``alaska`` set (as a field or a result) or Alaska's documented ``attributes`` present."""
    return snow.get("alaska") is not None or pairs.get("alaska") is not None or "attributes" in set(_keys(snow))
