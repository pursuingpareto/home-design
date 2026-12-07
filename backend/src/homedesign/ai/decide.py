"""From a request to an outcome, with bounded repair (D097; AI-001 §5).

MODEL-007's ``run_steps`` on the head is the only validity check: it is the function ``ApplyProposal``
runs, so an outcome ``proposal`` always applies on its base (MODEL-007 §5.2). Nothing here adjusts a
step: no value is clamped, rounded, or moved, and no step is dropped or reordered (D097).
"""

from __future__ import annotations

import copy
import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from homedesign.model.commands import content_equal, run_steps
from homedesign.model.paths import EntityAddresser, render
from homedesign.model.schema import Snapshot
from homedesign.model.validation import ValidationResult, _Collector, _scan_raw, text_problem

from .context import build_context
from .engine import (
    EngineIdentity,
    EngineReply,
    EngineRequest,
    EngineUnavailable,
    FailedAttempt,
    ProposalEngine,
    RawReply,
    RequestTooLarge,
    ThreadEntry,
)
from .limits import (
    EXPLANATION_MAX_CHARS,
    NO_CHANGE_REASON_MAX_CHARS,
    REQUEST_TEXT_MAX_CHARS,
    THREAD_MAX_PROPOSALS,
    UNSUPPORTED_MAX_CHARS,
    RequestLimiter,
)

DEADLINE_S = 60.0  # D095: one deadline for the whole request
MAX_REPAIRS = 2  # D097
CANCELLED_REASON = "The proposed steps cancel out; nothing would change."
# An ai code (§5.2): a reply that is not the reply shape, or over a size bound. Never returned by a model route.
MALFORMED_REPLY = "MALFORMED_REPLY"
MALFORMED_TOP_LEVEL_CODE = "VALIDATION_FAILED"

# The reply shape (§4.1): every key required, nothing else; the nullable fields may be null.
_REPLY_FIELDS = ("explanation", "steps", "unsupported", "no_change_reason")
_TEXT_BOUNDS = {"explanation": EXPLANATION_MAX_CHARS, "unsupported": UNSUPPORTED_MAX_CHARS, "no_change_reason": NO_CHANGE_REASON_MAX_CHARS}


@dataclass(frozen=True)
class ProposalOutcome:
    """The fields of D093's record that this module produces (§4.2). ``API-002`` adds the rest."""

    outcome: str  # proposal | no_change | invalid
    explanation: str
    steps: list[Any]  # as the engine wrote them, step references included (D101); empty unless a proposal
    unsupported: str | None
    no_change_reason: str | None
    attempts: tuple[dict[str, Any], ...]  # each failed attempt's error envelope, in order
    engine: EngineIdentity

    def to_dict(self) -> dict[str, Any]:
        return {
            "outcome": self.outcome,
            "explanation": self.explanation,
            "steps": copy.deepcopy(self.steps),
            "unsupported": self.unsupported,
            "no_change_reason": self.no_change_reason,
            "attempts": [copy.deepcopy(a) for a in self.attempts],
            "engine": self.engine.to_dict(),
        }


def error_envelope(result: ValidationResult) -> dict[str, Any]:
    """interfaces.md §7, as sent back for repair: the top-level code and each detail's path, code,
    value, and related_paths (D100 step paths); per-detail messages are left out, as in the API."""
    details = []
    for issue in result.issues:
        detail = issue.to_dict()
        detail.pop("message", None)
        details.append(detail)
    return {"code": result.code, "details": details}


def _malformed(path: str, value: Any = None) -> dict[str, Any]:
    detail: dict[str, Any] = {"path": path, "code": MALFORMED_REPLY}
    if value is not None:
        detail["value"] = value
    return {"code": MALFORMED_TOP_LEVEL_CODE, "details": [detail]}


class _DuplicateKey(ValueError):
    pass


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise _DuplicateKey(key)
        out[key] = value
    return out


def _reject_constant(literal: str) -> Any:
    raise ValueError(literal)  # NaN and Infinity are not JSON (D029)


def check_reply(reply: EngineReply | RawReply) -> tuple[Any, dict[str, Any] | None]:
    """The reply's JSON value, and the ``MALFORMED_REPLY`` errors if it is not the §4.1 shape within
    D105's bounds (one detail, at the first problem's path), else ``None``."""
    if isinstance(reply, RawReply):
        try:
            value = json.loads(reply.text, object_pairs_hook=_no_duplicates, parse_constant=_reject_constant)
        except ValueError:
            return reply.text, _malformed("")
        if reply.cut_off:  # stopped at the token limit: never complete (§7.2)
            return value, _malformed("")
    elif isinstance(reply, EngineReply):
        value = reply.to_value()
    else:
        return None, _malformed("")
    if not isinstance(value, dict):
        return value, _malformed("")
    for name in _REPLY_FIELDS:
        if name not in value:
            return value, _malformed(name)
    for name in sorted(set(value) - set(_REPLY_FIELDS)):
        # A key the store cannot hold is reported at the object's path, as the scan below does (D114).
        return value, _malformed("" if text_problem(name) is not None else render([name]))
    if not isinstance(value["explanation"], str):
        return value, _malformed("explanation")
    if not isinstance(value["steps"], list):
        return value, _malformed("steps")
    for name in ("unsupported", "no_change_reason"):
        if value[name] is not None and not isinstance(value[name], str):
            return value, _malformed(name)
    for name, bound in _TEXT_BOUNDS.items():
        text = value[name]
        if text is not None and len(text) > bound:
            return value, _malformed(name, len(text))
    if not value["steps"] and value["no_change_reason"] is None:
        return value, _malformed("no_change_reason")  # the engine must say why it proposes nothing
    # API-003 §6 (D113): the parser-level scan, as for a client's body. U+0000 or a lone surrogate
    # anywhere in the reply is malformed at that string's path (the object's path for a key).
    found = _Collector()
    _scan_raw(value, [], EntityAddresser(None, []), found, set())
    if found.issues:
        return value, _malformed(found.issues[0].path)  # the first, in the reply's order
    return value, None


def check_request(request_text: str, thread: Sequence[ThreadEntry]) -> None:
    """D105's bounds on what is sent; raises ``RequestTooLarge`` before the engine is called."""
    if len(request_text) > REQUEST_TEXT_MAX_CHARS:
        raise RequestTooLarge("request_text", f"A request is at most {REQUEST_TEXT_MAX_CHARS} characters.", len(request_text))
    if len(thread) >= THREAD_MAX_PROPOSALS:
        raise RequestTooLarge("thread", f"A thread holds at most {THREAD_MAX_PROPOSALS} proposals; start a new request.", len(thread))


def decide(
    head: Snapshot,
    request_text: str,
    thread: Sequence[ThreadEntry] = (),
    *,
    engine: ProposalEngine | None,
    actor_id: str,
    at: str,
    check_id: str,
    limiter: RequestLimiter | None = None,
    deadline: float | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> ProposalOutcome:
    """Decide the outcome of ``request_text`` on ``head`` (§5). Stores nothing.

    ``check_id`` is the ``apply_command_id`` of the check: the outcome does not depend on it, but the
    errors sent back name the IDs it mints, so ``API-002`` passes one minted from the proposal's ID
    (D041). ``deadline`` (absolute, on ``clock``) defaults to 60 s from now (D095).

    Raises ``EngineUnavailable`` (no engine, provider failure, deadline), ``RequestTooLarge`` (D105),
    or ``RequestLimited`` (from ``limiter``); none of them produces a record.
    """
    if deadline is None:
        deadline = clock() + DEADLINE_S
    if engine is None:
        raise EngineUnavailable("No AI engine is configured.")
    check_request(request_text, thread)
    context = build_context(head)
    if limiter is not None:
        limiter.acquire(actor_id)  # D104: counted here, once, since nothing below refuses the request

    attempts: list[FailedAttempt] = []
    identity = engine.identity
    explanation = ""

    def expired() -> bool:
        return clock() >= deadline

    for _ in range(1 + MAX_REPAIRS):
        if expired():
            raise EngineUnavailable("The AI did not answer in time.")
        reply = engine.propose(EngineRequest(request_text, context, tuple(thread), tuple(attempts)), deadline=deadline)
        identity = reply.identity or engine.identity
        value, problem = check_reply(reply)
        if isinstance(value, dict) and isinstance(value.get("explanation"), str) and text_problem(value["explanation"]) is None:
            explanation = value["explanation"]  # an explanation the store cannot hold is never kept (API-003 §6)
        else:
            explanation = ""
        if problem is not None:
            attempts.append(FailedAttempt(copy.deepcopy(value), problem))
            continue
        if not value["steps"]:
            return ProposalOutcome("no_change", explanation, [], None, value["no_change_reason"], _errors(attempts), identity)
        if expired():
            raise EngineUnavailable("The AI did not answer in time.")
        ran = run_steps(head, value["steps"], apply_command_id=check_id, actor_id=actor_id, at=at)
        if not ran.accepted:
            attempts.append(FailedAttempt(copy.deepcopy(value), error_envelope(ran.rejection)))
            continue
        if content_equal(head, ran.candidate):  # D045: never offered for approval (D092)
            return ProposalOutcome("no_change", explanation, [], None, CANCELLED_REASON, _errors(attempts), identity)
        return ProposalOutcome("proposal", explanation, copy.deepcopy(value["steps"]), value["unsupported"], None, _errors(attempts), identity)
    return ProposalOutcome("invalid", explanation, [], None, None, _errors(attempts), identity)


def _errors(attempts: list[FailedAttempt]) -> tuple[dict[str, Any], ...]:
    return tuple(copy.deepcopy(a.errors) for a in attempts)
