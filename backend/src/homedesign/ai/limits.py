"""The request limit (D095, D104; AI-001 §8.3) and the size bounds (D105; §8.4)."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Protocol

from homedesign.model.limits import PROPOSAL_MAX_STEPS

from .engine import RequestLimited

# D105: bounds on what goes to and comes from the engine (characters, not bytes).
REQUEST_TEXT_MAX_CHARS = 2_000
THREAD_MAX_PROPOSALS = 10  # a follow-up to the 10th proposal of a thread is refused
EXPLANATION_MAX_CHARS = 2_000
UNSUPPORTED_MAX_CHARS = 1_000
NO_CHANGE_REASON_MAX_CHARS = 1_000
STEPS_MAX = PROPOSAL_MAX_STEPS  # D092; checked by run_steps (PROPOSAL_STEP_COUNT)

# D095: 30 requests per actor per hour unless configured.
DEFAULT_REQUESTS_PER_HOUR = 30
WINDOW_S = 3600.0


class RequestLimiter(Protocol):
    def acquire(self, actor_id: str) -> None:
        """Count one request for ``actor_id``, or raise ``RequestLimited`` without counting it.

        ``decide`` calls it once per request, after every check that could refuse the request and
        immediately before the engine is first called, so only requests that reach the engine count
        (D104), whatever their outcome and however many repairs they take.
        """
        ...


class SlidingWindowLimiter:
    """A sliding one-hour window of request times per actor, in memory (D104).

    Per process and reset on restart: it fits today's single-process server. A shared limiter can
    replace it behind ``RequestLimiter`` when hosting is decided (open question 8).
    """

    def __init__(self, requests_per_hour: int = DEFAULT_REQUESTS_PER_HOUR, *, clock: Callable[[], float] = time.monotonic) -> None:
        if requests_per_hour < 1:
            raise ValueError("requests_per_hour must be positive")
        self.requests_per_hour = requests_per_hour
        self._clock = clock
        self._times: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def acquire(self, actor_id: str) -> None:
        with self._lock:
            now = self._clock()
            times = self._times.setdefault(actor_id, deque())
            while times and times[0] <= now - WINDOW_S:
                times.popleft()
            if len(times) >= self.requests_per_hour:
                # The oldest request in the window leaves it after this many seconds (Retry-After is whole seconds).
                raise RequestLimited(max(1, math.ceil(times[0] + WINDOW_S - now)))
            times.append(now)
