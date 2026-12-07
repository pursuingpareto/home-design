"""The engine interface: what an engine receives and returns, and the errors of this module (AI-001 §4, §8.2).

Only adapters know a provider (D095). Everything else, ``decide`` and ``API-002`` included, sees these types.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class EngineIdentity:
    """What D093 records as "the engine and its version"."""

    engine: str  # "scripted" or the provider's name, e.g. "anthropic"
    version: str  # scripted: "scripted-1"; LLM: "<model id from the response>/prompt-<n>"

    def to_dict(self) -> dict[str, str]:
        return {"engine": self.engine, "version": self.version}


@dataclass(frozen=True)
class EngineContext:
    """What the engine is told about the project (D096, §6). Built by ``context.build_context``.

    ``catalogs`` is the same for every project (the step and connection catalogs) and comes first in a
    provider's prompt, so its cache can reuse it; ``project`` and ``summary`` are per request.
    """

    catalogs: dict[str, Any]
    project: dict[str, Any]
    summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"catalogs": self.catalogs, "project": self.project, "summary": self.summary}


@dataclass(frozen=True)
class ThreadEntry:
    """An earlier proposal of the same thread (D093). ``API-002`` builds it from its records."""

    request_text: str
    outcome: str  # proposal | no_change | invalid
    explanation: str
    steps: list[Any]
    unsupported: str | None
    no_change_reason: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_text": self.request_text,
            "outcome": self.outcome,
            "explanation": self.explanation,
            "steps": self.steps,
            "unsupported": self.unsupported,
            "no_change_reason": self.no_change_reason,
        }


@dataclass(frozen=True)
class FailedAttempt:
    """An earlier attempt for this request (§5.2): the reply as received and the errors it got.

    ``reply`` is the reply's JSON value, or its text when it was not JSON. ``errors`` is the error
    envelope of interfaces.md §7: ``{"code", "details": [{path, code, value?, related_paths?}]}``.
    """

    reply: Any
    errors: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"reply": self.reply, "errors": self.errors}


@dataclass(frozen=True)
class EngineRequest:
    request_text: str
    context: EngineContext
    thread: tuple[ThreadEntry, ...] = ()  # oldest first
    attempts: tuple[FailedAttempt, ...] = ()  # this request's failed attempts, oldest first


@dataclass(frozen=True)
class EngineReply:
    """A reply as an engine wrote it. Its shape and bounds are checked by ``decide`` (§5.2), not here.

    ``steps`` are raw JSON values, meant to be ``ProposalStep``s; ``run_steps`` checks them.
    ``identity`` is the engine that wrote this reply when it differs from the engine's own (an LLM
    adapter names the model that answered, §4.1); ``None`` means ``engine.identity``.
    """

    explanation: Any
    steps: Any
    unsupported: Any = None
    no_change_reason: Any = None
    identity: EngineIdentity | None = field(default=None, compare=False)

    def to_value(self) -> dict[str, Any]:
        return {
            "explanation": self.explanation,
            "steps": self.steps,
            "unsupported": self.unsupported,
            "no_change_reason": self.no_change_reason,
        }


@dataclass(frozen=True)
class RawReply:
    """A reply as a provider sent it: JSON text not yet decoded (§7.2).

    ``cut_off`` is set when the provider stopped at its token limit; such a reply is a failed attempt
    whatever its text (§7.2).
    """

    text: str
    identity: EngineIdentity | None = None
    cut_off: bool = False


class ProposalEngine(Protocol):
    identity: EngineIdentity

    def propose(self, request: EngineRequest, *, deadline: float) -> EngineReply | RawReply:
        """Answer ``request`` by ``deadline`` (absolute, ``time.monotonic``), or raise ``EngineUnavailable``."""
        ...


# --- errors (§8.2). None of them produces a record (D095). ------------------------------------------


class AiError(Exception):
    """Base class of this module's errors. Messages never quote a key or the request text."""


class EngineUnavailable(AiError):
    """No engine is configured, the provider failed, or the deadline passed. ``API-002``: ``AI_UNAVAILABLE``, 503."""


class RequestLimited(AiError):
    """The actor's request limit is reached (§8.3). ``API-002``: 429 with ``Retry-After: retry_after_s``."""

    def __init__(self, retry_after_s: int) -> None:
        super().__init__(f"The request limit is reached; retry after {retry_after_s} s.")
        self.retry_after_s = retry_after_s


class RequestTooLarge(AiError):
    """The request text or the thread is over its bound (§8.4, D105). ``API-002``: ``VALIDATION_FAILED``.

    ``field`` is ``"request_text"`` or ``"thread"``; ``API-002`` sets the request path.
    """

    def __init__(self, field: str, message: str, value: int) -> None:
        super().__init__(message)
        self.field = field
        self.value = value
