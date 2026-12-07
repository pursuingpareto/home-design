"""The developer runner (AI-001 §9.3): one request against Reference House 001 v3, nothing stored.

    uv run python -m homedesign.ai.try "make it 40 feet wide"

Builds Reference House 001 v3 in memory, runs ``decide`` with the engine that ``HOMEDESIGN_AI_*``
configures, and prints the outcome, the steps, the attempts' errors, the engine, and the time. With
the Anthropic adapter it also prints each provider call's latency and token counts.

``--record DIR`` (with a live key, D103) also saves each provider exchange as a redacted recording for
the adapter's tests: no key, no headers but the content type and ``Retry-After``, no message ID, and
the prompt and project data replaced by their digest. It is not the evaluation (``TEST-004``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

from homedesign.model.commands import propose_create

from .decide import decide
from .engine import AiError
from .settings import AiConfigError, AiSettings, build_engine

PROJECT_ID = "17ac32e0-0b3b-518e-b568-adf98f41bcd0"
ACTOR_ID = "00000000-0000-4000-8000-000000000001"
CREATE_ID = "00000000-0000-4000-8000-0000000000c1"
CHECK_ID = "00000000-0000-4000-8000-0000000000c2"
AT = "2026-12-06T00:00:00Z"


def reference_house():
    """Reference House 001 v3, created as ``CreateReferenceProject`` creates it, with fixed IDs."""
    result = propose_create({"command_id": CREATE_ID, "type": "CreateReferenceProject", "args": {}}, project_id=PROJECT_ID, actor_id=ACTOR_ID, at=AT)
    return result.change.candidate


def _digest(value: Any) -> dict[str, Any]:
    text = json.dumps(value, sort_keys=True, ensure_ascii=False)
    return {"sha256": hashlib.sha256(text.encode()).hexdigest(), "chars": len(text)}


def redact_request(body: dict[str, Any]) -> dict[str, Any]:
    kept = {k: v for k, v in body.items() if k not in ("system", "messages")}
    return {**kept, "system": _digest(body.get("system")), "messages": _digest(body.get("messages"))}


def redact_response(body: Any) -> Any:
    if not isinstance(body, dict):
        return body
    body = dict(body)
    if "id" in body:
        body["id"] = "msg_redacted"
    body.pop("request_id", None)
    if isinstance(body.get("content"), list):
        body["content"] = [{**b, "signature": "redacted"} if isinstance(b, dict) and "signature" in b else b for b in body["content"]]
    return body


def recording_transport(directory: Path, name: str):
    import httpx2

    directory.mkdir(parents=True, exist_ok=True)
    inner = httpx2.HTTPTransport()

    class Recorder(httpx2.BaseTransport):
        calls = 0

        def handle_request(self, request: httpx2.Request) -> httpx2.Response:
            response = inner.handle_request(request)
            content = response.read()
            Recorder.calls += 1
            try:
                body: Any = json.loads(content)
            except ValueError:
                body = content.decode("utf-8", errors="replace")
            headers = {k: v for k, v in response.headers.items() if k.lower() in ("content-type", "retry-after")}
            record = {
                "source": f"Recorded from the Anthropic API on {time.strftime('%Y-%m-%d')} with homedesign.ai.try --record (D103); redacted.",
                "request": redact_request(json.loads(request.content)),
                "response": {"status": response.status_code, "headers": headers, "body": redact_response(body)},
            }
            path = directory / f"{name}-{Recorder.calls}.json"
            path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            # The body is already decoded: pass it on without the encoding and length headers.
            passed = {k: v for k, v in response.headers.items() if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")}
            return httpx2.Response(response.status_code, headers=passed, content=content, request=request)

        def close(self) -> None:
            inner.close()

    return Recorder()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m homedesign.ai.try", description=__doc__.split("\n\n")[0])
    parser.add_argument("request", help="the request, in words")
    parser.add_argument("--record", metavar="DIR", type=Path, help="save redacted provider exchanges to DIR (Anthropic adapter only)")
    parser.add_argument("--name", default="reply", help="file name prefix for --record")
    parser.add_argument("--max-tokens", type=int, help="override the adapter's max_tokens (to record a cut-off reply)")
    args = parser.parse_args(argv)

    try:
        settings = AiSettings.from_env()
    except AiConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2
    calls: list[dict[str, Any]] = []
    options: dict[str, Any] = {}
    if settings.engine == "anthropic":

        def observe(response: Any, seconds: float) -> None:
            usage = response.usage
            calls.append(
                {
                    "seconds": round(seconds, 2),
                    "model": response.model,
                    "stop_reason": response.stop_reason,
                    "input_tokens": usage.input_tokens,
                    "cache_creation_input_tokens": usage.cache_creation_input_tokens,
                    "cache_read_input_tokens": usage.cache_read_input_tokens,
                    "output_tokens": usage.output_tokens,
                }
            )

        options["on_response"] = observe
        if args.record:
            options["transport"] = recording_transport(args.record, args.name)
        if args.max_tokens:
            options["max_tokens"] = args.max_tokens
    engine = build_engine(settings, **options)

    head = reference_house()
    started = time.monotonic()
    try:
        outcome = decide(head, args.request, engine=engine, actor_id=ACTOR_ID, at=AT, check_id=CHECK_ID)
    except AiError as exc:
        print(f"{type(exc).__name__}: {exc} ({time.monotonic() - started:.2f} s)", file=sys.stderr)
        for call in calls:
            print("provider call:", json.dumps(call), file=sys.stderr)
        return 1
    print(json.dumps(outcome.to_dict(), indent=2, ensure_ascii=False))
    for call in calls:
        print("provider call:", json.dumps(call))
    print(f"outcome: {outcome.outcome}; attempts: {len(outcome.attempts) + 1 if outcome.outcome != 'invalid' else len(outcome.attempts)}; total {time.monotonic() - started:.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
