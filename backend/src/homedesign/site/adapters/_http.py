"""The adapters' one HTTP GET (SITE-001 §7.2, §7.4, §9), over ``httpx2``.

- **Deadline:** every attempt gets at most the time left before the lookup's deadline.
- **One retry** for a connection error or HTTP 502–504, if at least ``MIN_ATTEMPT_S`` is left; none for
  429 or any other status.
- **Privacy:** the URL carries the coordinates (and ASCE's token), and ``httpx2``'s exceptions quote it.
  A failure is reported as its exception class only, never its text, and is never chained or re-raised.
  ``quiet_http_loggers`` stops the HTTP clients' own request lines, which quote the URL at ``INFO``.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx2

RETRY_STATUSES = (502, 503, 504)
MIN_ATTEMPT_S = 1.0  # a retry with less time left than this is not attempted
# Every client the process uses logs request URLs at INFO (the coordinates and ASCE's token). The
# application sets them to WARNING (§9); httpx/httpcore are the test client's.
HTTP_LOGGERS = ("httpx2", "httpcore2", "httpx", "httpcore")


def quiet_http_loggers() -> None:
    for name in HTTP_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)


quiet_http_loggers()


@dataclass(frozen=True)
class Reply:
    """A reply's status and body. ``failure`` names the exception class when there was no reply."""

    status: int | None
    content: bytes = b""
    failure: str | None = None
    timed_out: bool = False


class HttpGetter:
    """GET with a deadline and one retry. ``transport`` replaces the network in tests (recorded replies)."""

    def __init__(self, *, transport: httpx2.BaseTransport | None = None, clock: Callable[[], float] = time.monotonic) -> None:
        self._client = httpx2.Client(transport=transport, follow_redirects=False)
        self._clock = clock

    def get(self, url: str, params: dict[str, str], *, deadline: float) -> Reply:
        reply = self._attempt(url, params, deadline)
        retry = reply.status in RETRY_STATUSES or (reply.failure is not None and not reply.timed_out)
        if retry and deadline - self._clock() >= MIN_ATTEMPT_S:
            reply = self._attempt(url, params, deadline)
        return reply

    def _attempt(self, url: str, params: dict[str, str], deadline: float) -> Reply:
        left = deadline - self._clock()
        if left <= 0:
            return Reply(None, failure="DeadlinePassed", timed_out=True)
        try:
            response = self._client.get(url, params=params, timeout=left)
            return Reply(response.status_code, response.content)
        except httpx2.TimeoutException as exc:
            return Reply(None, failure=type(exc).__name__, timed_out=True)
        except httpx2.HTTPError as exc:  # connection and protocol errors: the class only (§9)
            return Reply(None, failure=type(exc).__name__)


class Number(str):
    """A JSON number, kept as the text the reply wrote (the reported value is kept as sent, §7.2)."""


class _Unreadable(ValueError):
    pass


def _reject_constant(literal: str) -> None:
    raise _Unreadable(literal)


def read_json(content: bytes) -> object | None:
    """The reply body as JSON with numbers as ``Number`` text, or ``None`` if it is not JSON.

    USGS answers some points with HTTP 200 and a plain-text body under a JSON content type (§3.1).
    ``NaN`` and ``Infinity`` are not JSON and make the body unreadable.
    """
    import json

    try:
        return json.loads(content.decode("utf-8"), parse_float=Number, parse_int=Number, parse_constant=_reject_constant)
    except (UnicodeDecodeError, ValueError):
        return None
