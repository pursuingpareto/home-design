"""The LLM adapter: Anthropic, Claude Opus 5.5 by default (D102; AI-001 §7.2).

Uses the official ``anthropic`` SDK with structured outputs (``output_config.format``): the reply's shape
and each step's type are constrained, and each step's args are JSON text (D107), since the API refuses
the whole step schema as a grammar. The provider's constraint is a help, never the authority:
``decide`` re-checks every reply and ``run_steps`` every step.

- The key is passed in explicitly (``AiSettings`` reads it from ``HOMEDESIGN_AI_API_KEY`` only); the
  SDK's own environment variables and profiles are never consulted. It is never logged or shown.
- A refusal is ``no_change`` with a fixed reason; there is no fallback model (D102), so a record names
  the one model that answered.
- Every HTTP attempt, the SDK's retries included, gets the time left before the request's deadline.
"""

from __future__ import annotations

import contextvars
import copy
import json
import logging
import time
from collections.abc import Callable
from functools import cache
from importlib import resources
from typing import Any

import anthropic
import httpx2

from homedesign.model.commands import PROPOSAL_STEP_ADAPTER
from homedesign.model.jcs import canonical_json

from ..engine import EngineIdentity, EngineReply, EngineRequest, EngineUnavailable, RawReply
from ..limits import EXPLANATION_MAX_CHARS, NO_CHANGE_REASON_MAX_CHARS, STEPS_MAX, UNSUPPORTED_MAX_CHARS

log = logging.getLogger("homedesign.ai")
# The SDK logs each request's body (the project data and the request text) at DEBUG. Server logs carry
# no project content (dependencies.md §9), so its logger stops at INFO whatever the root level is.
logging.getLogger("anthropic").setLevel(logging.INFO)

PROVIDER = "anthropic"
PROMPT_VERSION = 1  # ai/prompts/proposal-<n>.md; part of the engine version (§4.1, §7.3)
BASE_URL = "https://api.anthropic.com"  # fixed, so ANTHROPIC_BASE_URL in the environment is not used
MAX_TOKENS = 16_000
EFFORT = "medium"  # Claude Opus 5.5's default, set explicitly; versioned with the prompt
MAX_RETRIES = 2  # the SDK's default: connection errors, 408, 409, 429, and 5xx
REFUSAL_REASON = "The AI declined this request."

_deadline: contextvars.ContextVar[float | None] = contextvars.ContextVar("homedesign_ai_deadline", default=None)


@cache
def prompt_text(version: int = PROMPT_VERSION) -> str:
    return resources.files("homedesign.ai").joinpath("prompts", f"proposal-{version}.md").read_text(encoding="utf-8")


def step_types() -> list[str]:
    """The 12 proposable step types, in the order of ``PROPOSAL_STEP_ADAPTER``'s schema (D092)."""
    schema = PROPOSAL_STEP_ADAPTER.json_schema()
    defs = schema["$defs"]
    return [defs[ref["$ref"].split("/")[-1]]["properties"]["type"]["const"] for ref in schema["oneOf"]]


def _text(description: str, max_chars: int, nullable: bool) -> dict[str, Any]:
    text = {"type": "string", "maxLength": max_chars}
    if nullable:
        return {"anyOf": [text, {"type": "null"}], "description": description}
    return {**text, "description": description}


@cache
def _reply_schema() -> dict[str, Any]:
    # D107: the API refuses the whole step schema as a grammar ("The compiled grammar is too large"; 10
    # or more of the 12 step types are refused). The schema fixes the reply's shape and each step's type;
    # each step's args are JSON text, decoded by ``decode_reply``. The full step schema is in the
    # prompt's step catalog, and ``run_steps`` checks every step as before.
    step = {
        "type": "object",
        "properties": {
            "type": {"enum": step_types(), "description": "The step type."},
            "args": {"type": "string", "description": "The step's args object as JSON text, per the step catalog's schema for this type."},
        },
        "required": ["type", "args"],
        "additionalProperties": False,
    }
    reply = {
        "type": "object",
        "properties": {
            "explanation": _text("What the steps change, in plain words.", EXPLANATION_MAX_CHARS, nullable=False),
            "steps": {"type": "array", "items": step, "maxItems": STEPS_MAX, "description": "The steps, in order; empty when nothing is proposed."},
            "unsupported": _text("The part of the request the steps do not do, or null.", UNSUPPORTED_MAX_CHARS, nullable=True),
            "no_change_reason": _text("Why no steps are proposed, or null when there are steps.", NO_CHANGE_REASON_MAX_CHARS, nullable=True),
        },
        "required": ["explanation", "steps", "unsupported", "no_change_reason"],
        "additionalProperties": False,
    }
    # The SDK's rewrite into the API's dialect: additionalProperties: false on every object, and
    # constraints the API does not accept (lengths, item counts) moved into descriptions.
    return anthropic.transform_schema(reply)


def reply_schema() -> dict[str, Any]:
    """The reply schema sent to the provider; its step types come from ``PROPOSAL_STEP_ADAPTER`` (D028, D107)."""
    return copy.deepcopy(_reply_schema())


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate key {key!r}")
        out[key] = value
    return out


def _reject_constant(literal: str) -> Any:
    raise ValueError(literal)


def decode_reply(text: str) -> str:
    """D107: the reply with each step's ``args`` JSON text decoded into the object it encodes, as JSON
    text again for ``decide``. Nothing else changes. Text that is not a JSON object is returned as it
    is (``decide`` reports it), and an ``args`` text that does not decode to an object stays a string,
    which ``run_steps`` reports at ``steps[k].args``, so the engine can repair it."""
    try:
        value = json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_reject_constant)
    except ValueError:
        return text
    steps = value.get("steps") if isinstance(value, dict) else None
    if not isinstance(steps, list):
        return text
    for step in steps:
        if isinstance(step, dict) and isinstance(step.get("args"), str):
            try:
                args = json.loads(step["args"], object_pairs_hook=_no_duplicates, parse_constant=_reject_constant)
            except ValueError:
                continue
            if isinstance(args, dict):
                step["args"] = args
    return json.dumps(value, ensure_ascii=False)


def _json(value: Any) -> str:
    return canonical_json(value).decode("utf-8")


def build_params(request: EngineRequest, model: str, max_tokens: int = MAX_TOKENS) -> dict[str, Any]:
    """The Messages API request: the static parts first (prompt, catalogs), so the provider's cache can
    reuse them, then the project, then the thread, the request, and the attempts (§7.3)."""
    ctx = request.context
    system = [
        {"type": "text", "text": prompt_text()},
        {"type": "text", "text": "Step and connection catalogs (JSON):\n" + _json(ctx.catalogs), "cache_control": {"type": "ephemeral"}},
    ]
    project = {"project": ctx.project, "summary": ctx.summary}
    turn = {
        "thread": [entry.to_dict() for entry in request.thread],
        "request": request.request_text,
        "attempts": [attempt.to_dict() for attempt in request.attempts],
    }
    content = [
        {"type": "text", "text": "Project data (JSON):\n" + _json(project), "cache_control": {"type": "ephemeral"}},
        {"type": "text", "text": "Thread, request, and earlier attempts (JSON):\n" + _json(turn)},
    ]
    return {
        "model": model,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": content}],
        "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": reply_schema()}},
    }


class DeadlineTransport(httpx2.BaseTransport):
    """Gives every HTTP attempt at most the time left before the request's deadline, and fails an
    attempt that starts after it, so the SDK's retries stay within the deadline (§5.4, §7.2)."""

    def __init__(self, inner: httpx2.BaseTransport, clock: Callable[[], float] = time.monotonic) -> None:
        self._inner = inner
        self._clock = clock

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        deadline = _deadline.get()
        if deadline is not None:
            left = deadline - self._clock()
            if left <= 0:
                raise httpx2.ConnectTimeout("The request's deadline has passed.", request=request)
            timeouts = dict(request.extensions.get("timeout") or {})
            for phase in ("connect", "read", "write", "pool"):
                current = timeouts.get(phase)
                timeouts[phase] = left if current is None else min(current, left)
            request.extensions["timeout"] = timeouts
        return self._inner.handle_request(request)

    def close(self) -> None:
        self._inner.close()


class AnthropicEngine:
    """``ProposalEngine`` for Anthropic's Messages API."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        transport: httpx2.BaseTransport | None = None,
        max_retries: int = MAX_RETRIES,
        max_tokens: int = MAX_TOKENS,
        clock: Callable[[], float] = time.monotonic,
        on_response: Callable[[Any, float], None] | None = None,
    ) -> None:
        self.model = model
        self.max_tokens = max_tokens
        # Before any reply; each reply names the model that answered (§4.1).
        self.identity = EngineIdentity(PROVIDER, f"{model}/prompt-{PROMPT_VERSION}")
        self._clock = clock
        self._on_response = on_response
        self._client = anthropic.Anthropic(
            api_key=api_key,
            base_url=BASE_URL,
            max_retries=max_retries,
            http_client=anthropic.DefaultHttpxClient(transport=DeadlineTransport(transport or httpx2.HTTPTransport(), clock)),
        )

    def __repr__(self) -> str:
        return f"AnthropicEngine(model={self.model!r})"

    def propose(self, request: EngineRequest, *, deadline: float) -> EngineReply | RawReply:
        left = deadline - self._clock()
        if left <= 0:
            raise EngineUnavailable("The AI did not answer in time.")
        params = build_params(request, self.model, self.max_tokens)
        token = _deadline.set(deadline)
        started = self._clock()
        try:
            response = self._client.with_options(timeout=left).messages.create(**params)
        except anthropic.APITimeoutError as exc:
            raise EngineUnavailable("The AI did not answer in time.") from exc
        except anthropic.APIConnectionError as exc:
            raise EngineUnavailable("The AI provider could not be reached.") from exc
        except anthropic.APIStatusError as exc:
            status = exc.status_code
            if status == 429 or status >= 500:
                raise EngineUnavailable(f"The AI provider is unavailable (HTTP {status}).") from exc
            # A configuration error (bad key, model, or request): logged once, without the key or the request.
            log.error(
                "The AI provider refused the request: HTTP %s (%s). Check HOMEDESIGN_AI_API_KEY and HOMEDESIGN_AI_MODEL.",
                status,
                getattr(exc, "type", None) or "unknown error type",
            )
            raise EngineUnavailable(f"The AI provider refused the request (HTTP {status}).") from exc
        finally:
            _deadline.reset(token)
        if self._on_response is not None:
            self._on_response(response, self._clock() - started)

        identity = EngineIdentity(PROVIDER, f"{response.model}/prompt-{PROMPT_VERSION}")
        if response.stop_reason == "refusal":
            return EngineReply(explanation="", steps=[], unsupported=None, no_change_reason=REFUSAL_REASON, identity=identity)
        text = "".join(block.text for block in response.content if block.type == "text")
        return RawReply(text=decode_reply(text), identity=identity, cut_off=response.stop_reason == "max_tokens")
