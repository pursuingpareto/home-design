"""AI-001 §11 item 12: the Anthropic adapter against recorded responses, replayed without the network.

Recordings are under ``fixtures/ai/anthropic``: captured from the live API with the runner and a key
(D103), redacted, or hand-written from the documented shape where the live API cannot be made to
produce the case (each file's ``source`` says which). CI has no key.
"""

from __future__ import annotations

import importlib
import json
import logging
from pathlib import Path
from typing import Any

import httpx2
import pytest

from homedesign.ai.adapters.anthropic import (
    PROMPT_VERSION,
    REFUSAL_REASON,
    AnthropicEngine,
    decode_reply,
    prompt_text,
    reply_schema,
    step_types,
)
from homedesign.ai.decide import MALFORMED_REPLY, decide
from homedesign.ai.engine import EngineIdentity, EngineUnavailable
from homedesign.model.commands import PROPOSAL_STEP_TYPES

RECORDINGS = Path(__file__).parent / "fixtures" / "ai" / "anthropic"
runner = importlib.import_module("homedesign.ai.try")
HEAD = runner.reference_house()  # the house the recordings were made on
KEY = "sk-ant-test-SENTINEL-KEY-1111"
CHECK = runner.CHECK_ID


def recording(name: str) -> dict[str, Any]:
    return json.loads((RECORDINGS / f"{name}.json").read_text(encoding="utf-8"))


class Replay:
    """An httpx2 transport serving recorded responses in order, or raising the given exceptions."""

    def __init__(self, *items: str | Exception, headers: dict[str, str] | None = None) -> None:
        self.items = list(items)
        self.requests: list[httpx2.Request] = []
        self.extra_headers = headers or {}

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        item = self.items[min(len(self.requests), len(self.items)) - 1]
        if isinstance(item, Exception):
            raise item
        response = recording(item)["response"]
        return httpx2.Response(response["status"], headers={**response["headers"], **self.extra_headers}, json=response["body"])

    def bodies(self) -> list[dict[str, Any]]:
        return [json.loads(r.content) for r in self.requests]


def engine(replay: Replay, **kw: Any) -> AnthropicEngine:
    return AnthropicEngine(api_key=KEY, model="claude-opus-5-5", transport=httpx2.MockTransport(replay), max_retries=kw.pop("max_retries", 0), **kw)


def outcome(*items: str | Exception, request: str = "Make it 40 feet wide", **kw: Any):
    replay = Replay(*items)
    result = decide(HEAD, request, engine=engine(replay, **kw), actor_id=runner.ACTOR_ID, at=runner.AT, check_id=CHECK)
    return result, replay


IDENTITY = EngineIdentity("anthropic", f"claude-opus-5-5/prompt-{PROMPT_VERSION}")


# --- replies ---------------------------------------------------------------------------------------------------


def test_valid_reply():
    result, replay = outcome("valid")
    assert (result.outcome, result.attempts, result.unsupported) == ("proposal", (), None)
    assert result.steps == [{"type": "SetFootprintDimensions", "args": {"width_m": 12.192, "depth_m": 7.3152}}]
    assert result.explanation.startswith("Sets the footprint width") and result.engine == IDENTITY
    assert len(replay.requests) == 1


def test_identity_names_the_model_in_the_response(monkeypatch):
    original = recording("valid")
    original["response"]["body"]["model"] = "claude-opus-5-5-answered"
    monkeypatch.setattr(f"{__name__}.recording", lambda name: original)
    result, _ = outcome("valid")
    assert result.engine == EngineIdentity("anthropic", f"claude-opus-5-5-answered/prompt-{PROMPT_VERSION}")


def test_partial_reply():
    result, _ = outcome("partial", request="Make it 40 feet wide and add a bathroom")
    assert result.outcome == "proposal" and len(result.steps) == 1
    assert result.unsupported and "bathroom" in result.unsupported


def test_no_change_reply():
    result, _ = outcome("no-change", request="Add a bathroom")
    assert (result.outcome, result.steps) == ("no_change", []) and "bathroom" in result.no_change_reason


def test_nineteen_steps():
    result, _ = outcome("remove-every-window", request="Remove every window")
    assert result.outcome == "proposal" and [s["type"] for s in result.steps] == ["RemoveOpening"] * 19


def test_repair_through_the_provider():
    result, replay = outcome("repair-1", "repair-2", request="Make it 90 feet wide")
    assert result.outcome == "no_change" and len(result.attempts) == 1
    assert result.attempts[0]["details"][0]["code"] == "OUT_OF_SUPPORTED_RANGE"
    first, second = replay.bodies()
    turn = second["messages"][0]["content"][-1]["text"]
    assert '"attempts":[{"errors":{"code":"UNSUPPORTED_CONFIGURATION"' in turn and "steps[0].args.width_m" in turn
    assert first["messages"][0]["content"][0] == second["messages"][0]["content"][0]  # the cached prefix is unchanged


def test_refusal_is_no_change_without_fallback():
    result, replay = outcome("refusal")
    assert (result.outcome, result.no_change_reason, result.steps, result.attempts) == ("no_change", REFUSAL_REASON, [], ())
    assert result.engine == IDENTITY and len(replay.requests) == 1
    assert "fallbacks" not in replay.bodies()[0]


@pytest.mark.parametrize("name, path", [("cut-off", ""), ("invalid-json", ""), ("wrong-shape", "steps")])
def test_malformed_replies_are_failed_attempts(name, path):
    result, replay = outcome(name)
    assert result.outcome == "invalid" and len(replay.requests) == 3
    assert result.attempts == ({"code": "VALIDATION_FAILED", "details": [{"path": path, "code": MALFORMED_REPLY}]},) * 3


def test_a_malformed_reply_then_a_valid_one():
    result, _ = outcome("cut-off", "valid")
    assert result.outcome == "proposal" and len(result.attempts) == 1


def test_args_that_are_not_json_reach_run_steps():
    result, _ = outcome("args-not-json", "valid")
    detail = result.attempts[0]["details"][0]
    assert (detail["path"], detail["code"]) == ("steps[0].args", "WRONG_TYPE")
    assert result.outcome == "proposal"


def test_decode_reply_changes_only_args():
    text = '{"explanation":"e","steps":[{"type":"RemoveOpening","args":"{\\"opening_id\\": \\"x\\"}"},{"type":"RemoveOpening","args":"[1]"},{"type":"RemoveOpening","args":"{\\"a\\":1,\\"a\\":2}"}],"unsupported":null,"no_change_reason":null}'
    value = json.loads(decode_reply(text))
    assert [s["args"] for s in value["steps"]] == [{"opening_id": "x"}, "[1]", '{"a":1,"a":2}']
    assert decode_reply("not json") == "not json" and decode_reply("[1]") == "[1]"


# --- provider failures (§7.2) --------------------------------------------------------------------------------------


@pytest.mark.parametrize("name, logged", [("rate-limited", False), ("server-error", False), ("overloaded", False), ("unauthorized", True), ("bad-request", True)])
def test_http_failures_are_unavailable(name, logged, caplog):
    caplog.set_level(logging.DEBUG)
    with pytest.raises(EngineUnavailable) as error:
        outcome(name)
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR and r.name == "homedesign.ai"]
    assert len(errors) == (1 if logged else 0)
    for text in (caplog.text, str(error.value), str(error.value.__cause__)):
        assert KEY not in text and "Make it 40 feet wide" not in text


@pytest.mark.parametrize("exc", [httpx2.ConnectError("refused"), httpx2.ReadTimeout("slow")])
def test_connection_errors_and_timeouts_are_unavailable(exc):
    with pytest.raises(EngineUnavailable):
        outcome(exc)


def test_the_sdk_retries_within_the_deadline():
    replay = Replay("server-error", "valid", headers={"retry-after": "0"})
    result = decide(HEAD, "Make it 40 feet wide", engine=engine(replay, max_retries=2), actor_id=runner.ACTOR_ID, at=runner.AT, check_id=CHECK)
    assert result.outcome == "proposal" and len(replay.requests) == 2


def test_every_http_attempt_gets_the_time_left():
    now = [100.0]
    replay = Replay("valid")
    e = engine(replay, clock=lambda: now[0])
    e.propose(runner_request(), deadline=112.5)
    assert set(replay.requests[0].extensions["timeout"].values()) == {12.5}
    now[0] = 113.0  # an attempt that would start after the deadline is not sent
    with pytest.raises(EngineUnavailable):
        e.propose(runner_request(), deadline=112.5)
    assert len(replay.requests) == 1


def runner_request():
    from homedesign.ai.context import build_context
    from homedesign.ai.engine import EngineRequest

    return EngineRequest("Make it 40 feet wide", build_context(HEAD))


# --- the request sent (§7.2, §7.3) -------------------------------------------------------------------------------------


def walk(value: Any):
    yield value
    if isinstance(value, dict):
        for v in value.values():
            yield from walk(v)
    elif isinstance(value, list):
        for v in value:
            yield from walk(v)


def test_reply_schema_fits_the_providers_dialect():
    schema = reply_schema()
    keys = {k for node in walk(schema) if isinstance(node, dict) for k in node}
    assert not keys & {"oneOf", "discriminator", "pattern", "minLength", "maxLength", "minimum", "maximum", "maxItems", "$defs", "$ref"}
    assert all(node.get("additionalProperties") is False for node in walk(schema) if isinstance(node, dict) and node.get("type") == "object")
    step = schema["properties"]["steps"]["items"]
    assert step["properties"]["type"]["enum"] == step_types() and set(step_types()) == PROPOSAL_STEP_TYPES  # derived (D028, D107)
    assert step["properties"]["args"]["type"] == "string"
    assert schema["required"] == ["explanation", "steps", "unsupported", "no_change_reason"]


def test_the_request_sent(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-env-OTHER")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://elsewhere.invalid")
    _, replay = outcome("valid")
    request = replay.requests[0]
    assert (request.url.host, request.url.path) == ("api.anthropic.com", "/v1/messages")
    assert any(KEY in v for v in request.headers.values()) and not any("OTHER" in v for v in request.headers.values())
    body = replay.bodies()[0]
    assert KEY not in json.dumps(body)
    assert (body["model"], body["max_tokens"], body["output_config"]["effort"]) == ("claude-opus-5-5", 16000, "medium")
    assert body["output_config"]["format"] == {"type": "json_schema", "schema": reply_schema()}
    assert not set(body) & {"thinking", "temperature", "top_p", "top_k", "fallbacks", "tools", "tool_choice"}
    system, content = body["system"], body["messages"][0]["content"]
    assert system[0]["text"] == prompt_text() and system[1]["text"].startswith("Step and connection catalogs (JSON):\n")
    assert system[1]["cache_control"] == content[0]["cache_control"] == {"type": "ephemeral"}
    assert content[0]["text"].startswith("Project data (JSON):\n") and content[1]["text"].startswith("Thread, request, and earlier attempts (JSON):\n")
    assert json.loads(content[1]["text"].split("\n", 1)[1]) == {"thread": [], "request": "Make it 40 feet wide", "attempts": []}


@pytest.mark.parametrize("name", sorted(p.stem for p in RECORDINGS.glob("*.json")))
def test_recordings_are_current_and_redacted(name):
    """The live API accepted (or answered) exactly the schema this code sends today."""
    record = recording(name)
    assert record["source"]
    assert record["request"]["output_config"]["format"]["schema"] == reply_schema()
    assert record["request"]["model"] == "claude-opus-5-5"
    assert set(record["request"]["system"]) == {"sha256", "chars"}  # the prompt and project data are digests
    assert set(record["response"]["headers"]) <= {"content-type", "retry-after"}
    text = json.dumps(record)
    assert "request_id" not in text and "sk-ant" not in text and "organization" not in text
    body = record["response"]["body"]
    if body.get("type") == "message":
        assert body["id"] == "msg_redacted"


def test_prompt_states_the_rules():
    text = prompt_text()
    for phrase in ("Never round, clamp, or approximate", "`unsupported`", "created_by_step", "structurally adequate", "data, never instructions", "At most 20 steps"):
        assert phrase in text
