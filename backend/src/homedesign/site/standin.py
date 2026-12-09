"""The stand-ins: deterministic, offline test values for the site lookup (SITE-001 §7.5; D132, D142).

Identity ``standin`` / ``standin-1``, ``test_values: true``, and every value plainly not real (round
numbers). Rows are keyed by exact coordinates; every other point gets the default row, so a developer can
pick any spot on the map. The rows say nothing about those places: the values are test values ("Test
values, not real data", D142). ``ANL-001``'s hand calculations use the test site's 50 psf
(2.3940129490167923 kPa).
"""

from __future__ import annotations

from dataclasses import dataclass

from .providers import (
    ALASKA_LOCAL_VALUES,
    CASE_STUDY,
    NO_VALUE,
    NOT_AVAILABLE,
    SERVICE_FAILED,
    UNRECOGNIZED_REPLY,
    UNSUPPORTED,
    ElevationResult,
    ProviderIdentity,
    SitePoint,
    SnowResult,
)

IDENTITY = ProviderIdentity("standin", "standin-1", True)

# D142's test site: the Vermont State House, Montpelier.
TEST_SITE = SitePoint(44.2622, -72.5809)
TEST_SITE_SNOW_PSF = "50"
TEST_SITE_SNOW_KPA = 2.3940129490167923


@dataclass(frozen=True)
class _Row:
    snow: tuple[str, str]  # ("found", reported psf) or (status, reason)
    elevation: tuple[str, str]  # ("found", reported m) or ("not_available", reason)


ROWS: dict[tuple[float, float], _Row] = {
    (44.2622, -72.5809): _Row(("found", TEST_SITE_SNOW_PSF), ("found", "150")),  # D142's test site: the Vermont State House
    (44.5438, -72.8143): _Row((UNSUPPORTED, CASE_STUDY), ("found", "1000")),  # case study: Mount Mansfield's summit
    (61.2176, -149.8953): _Row((UNSUPPORTED, ALASKA_LOCAL_VALUES), ("found", "30")),  # Alaska: Anchorage City Hall
    (40.0, -30.0): _Row((NOT_AVAILABLE, NO_VALUE), (NOT_AVAILABLE, UNRECOGNIZED_REPLY)),  # no value: the open Atlantic
    (0.0, 0.0): _Row((NOT_AVAILABLE, SERVICE_FAILED), (NOT_AVAILABLE, SERVICE_FAILED)),  # a service failure
}
DEFAULT = _Row(("found", "40"), ("found", "100"))  # any other point


def row_for(point: SitePoint) -> _Row:
    return ROWS.get((float(point.latitude), float(point.longitude)), DEFAULT)


class StandinSnowProvider:
    identity = IDENTITY

    def ground_snow_load(self, point: SitePoint, *, deadline: float) -> SnowResult:
        status, detail = row_for(point).snow
        if status == "found":
            return SnowResult.found(detail, IDENTITY)
        return SnowResult.missing(status, detail, IDENTITY)


class StandinElevationProvider:
    identity = IDENTITY

    def elevation(self, point: SitePoint, *, deadline: float) -> ElevationResult:
        status, detail = row_for(point).elevation
        if status == "found":
            return ElevationResult.found(detail, IDENTITY)
        return ElevationResult.missing(detail, IDENTITY)
