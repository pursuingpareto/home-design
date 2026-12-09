"""The site-lookup limit (SITE-001 §6.1 step 3; D145): 10 lookups per actor per hour unless configured."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Protocol

DEFAULT_LOOKUPS_PER_HOUR = 10
WINDOW_S = 3600.0


class LookupLimited(Exception):
    """The actor's lookup limit is reached. ``project`` maps it to 429 ``SITE_LOOKUP_LIMITED`` (§6.4)."""

    def __init__(self, retry_after_s: int) -> None:
        super().__init__("The site lookup limit is reached.")
        self.retry_after_s = retry_after_s


class LookupLimiter(Protocol):
    def acquire(self, actor_id: str) -> None:
        """Count one lookup for ``actor_id``, or raise ``LookupLimited`` without counting it.

        Called once per set that will ask at least one configured provider, before any is asked (D145):
        reused results and ``none`` providers do not count.
        """
        ...


class SlidingWindowLimiter:
    """A sliding one-hour window of lookup times per actor, in memory, as the AI's limiter (D104, D145).

    Per process and reset on restart; a shared limiter can replace it when hosting is decided (open question 8).
    """

    def __init__(self, lookups_per_hour: int = DEFAULT_LOOKUPS_PER_HOUR, *, clock: Callable[[], float] = time.monotonic) -> None:
        if lookups_per_hour < 1:
            raise ValueError("lookups_per_hour must be positive")
        self.lookups_per_hour = lookups_per_hour
        self._clock = clock
        self._times: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def acquire(self, actor_id: str) -> None:
        with self._lock:
            now = self._clock()
            times = self._times.setdefault(actor_id, deque())
            while times and times[0] <= now - WINDOW_S:
                times.popleft()
            if len(times) >= self.lookups_per_hour:
                raise LookupLimited(max(1, math.ceil(times[0] + WINDOW_S - now)))
            times.append(now)
