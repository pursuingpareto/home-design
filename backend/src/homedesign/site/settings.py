"""Site-lookup configuration from the environment (SITE-001 §7.6). The ASCE token is never logged or shown.

Read here rather than in ``api`` so that ``site`` imports nothing from ``api``; ``api`` wires it into the
application, as ``AiSettings``.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

import httpx2

from .limits import DEFAULT_LOOKUPS_PER_HOUR, LookupLimiter, SlidingWindowLimiter
from .lookup import SiteLookup
from .providers import ElevationProvider, NoElevationProvider, NoSnowProvider, SnowLoadProvider

SNOW_PROVIDERS = ("none", "standin", "asce")
ELEVATION_PROVIDERS = ("none", "standin", "usgs")


class SiteConfigError(ValueError):
    """The server refuses to start with this site configuration. Messages never quote the token."""


@dataclass(frozen=True)
class SiteSettings:
    snow: str = "none"  # D132: off unless configured
    asce_token: str | None = field(default=None, repr=False)
    elevation: str = "none"
    lookups_per_hour: int = DEFAULT_LOOKUPS_PER_HOUR

    def __post_init__(self) -> None:
        if self.snow not in SNOW_PROVIDERS:
            raise SiteConfigError("HOMEDESIGN_SITE_SNOW must be 'none', 'standin', or 'asce'.")
        if self.elevation not in ELEVATION_PROVIDERS:
            raise SiteConfigError("HOMEDESIGN_SITE_ELEVATION must be 'none', 'standin', or 'usgs'.")
        if self.snow == "asce" and not self.asce_token:
            raise SiteConfigError("HOMEDESIGN_SITE_ASCE_TOKEN is required when HOMEDESIGN_SITE_SNOW=asce.")
        if isinstance(self.lookups_per_hour, bool) or not isinstance(self.lookups_per_hour, int) or self.lookups_per_hour < 1:
            raise SiteConfigError("HOMEDESIGN_SITE_LOOKUPS_PER_HOUR must be a positive integer.")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "SiteSettings":
        env = os.environ if env is None else env
        raw_limit = env.get("HOMEDESIGN_SITE_LOOKUPS_PER_HOUR", "").strip()
        try:
            limit = int(raw_limit) if raw_limit else DEFAULT_LOOKUPS_PER_HOUR
        except ValueError:
            raise SiteConfigError("HOMEDESIGN_SITE_LOOKUPS_PER_HOUR must be a positive integer.") from None
        return cls(
            snow=env.get("HOMEDESIGN_SITE_SNOW", "").strip() or "none",
            asce_token=env.get("HOMEDESIGN_SITE_ASCE_TOKEN") or None,
            elevation=env.get("HOMEDESIGN_SITE_ELEVATION", "").strip() or "none",
            lookups_per_hour=limit,
        )


def build_providers(settings: SiteSettings, *, transport: httpx2.BaseTransport | None = None,
                    clock: Callable[[], float] = time.monotonic) -> tuple[SnowLoadProvider, ElevationProvider]:
    """The configured providers. ``transport`` replaces the network for the live adapters (recorded replies)."""
    snow: SnowLoadProvider = NoSnowProvider()
    elevation: ElevationProvider = NoElevationProvider()
    if settings.snow == "standin" or settings.elevation == "standin":
        from .standin import StandinElevationProvider, StandinSnowProvider

        if settings.snow == "standin":
            snow = StandinSnowProvider()
        if settings.elevation == "standin":
            elevation = StandinElevationProvider()
    if settings.snow == "asce":
        from .adapters.asce import AsceSnowProvider

        assert settings.asce_token is not None  # checked in __post_init__
        snow = AsceSnowProvider(token=settings.asce_token, transport=transport, clock=clock)
    if settings.elevation == "usgs":
        from .adapters.usgs import UsgsElevationProvider

        elevation = UsgsElevationProvider(transport=transport, clock=clock)
    return snow, elevation


def build_lookup(settings: SiteSettings, *, limiter: LookupLimiter | None = None, transport: httpx2.BaseTransport | None = None,
                 clock: Callable[[], float] = time.monotonic) -> SiteLookup:
    snow, elevation = build_providers(settings, transport=transport, clock=clock)
    return SiteLookup(snow, elevation, limiter or SlidingWindowLimiter(settings.lookups_per_hour), clock=clock,
                      lookups_per_hour=settings.lookups_per_hour)
