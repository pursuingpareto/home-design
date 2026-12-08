"""Run the VS-03 evaluation set (TEST-004 §10.3, D124) against the configured engine and write a results file.

Usage (from backend/, with the product owner's opt-in key in the environment, D103):

    HOMEDESIGN_AI_ENGINE=anthropic HOMEDESIGN_AI_API_KEY=... \\
        uv run python tests/evaluation/run.py --repeat 3 --out ../tests/evaluation/runs/<date>-<model>.json

It builds the houses with fixed IDs, runs `decide` on each request with the engine `HOMEDESIGN_AI_*` configures
(`AiSettings.from_env()`, which refuses the Anthropic engine without a key), times each request, and writes the
results: per request and repetition the outcome, steps, `unsupported` or reason, attempts, pass or fail with the
reason, the claim hits, the latency, and the provider calls' token counts. No limiter: the request limit (D104)
belongs to the route, which this runner does not use. Never run by `check.sh` or CI (D095); results are reported,
not gated (D098). A results file holds no key and no account identifiers.

`--engine scripted` runs the set against the scripted engine without a key (to try the runner itself).
"""

from __future__ import annotations

import argparse
import datetime
import json
import statistics
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests, for `evaluation`

from evaluation.cases import ACTOR_ID, AT, CASES, HOUSES, Case, claim_hits, context_for, score  # noqa: E402
from homedesign.ai.context import CONTEXT_FORMAT  # noqa: E402
from homedesign.ai.decide import decide  # noqa: E402
from homedesign.ai.engine import AiError, ThreadEntry  # noqa: E402
from homedesign.ai.settings import AiConfigError, AiSettings, build_engine  # noqa: E402
from homedesign.api.app import PROVIDERS  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
RUNS_DIR = REPO_ROOT / "tests" / "evaluation" / "runs"
CHECK_ID = "00000000-0000-4000-8000-0000000000c2"
FORMAT = "vs03-evaluation-1"


def run_case(case: Case, engine: Any, calls: list[dict[str, Any]], thread: tuple[ThreadEntry, ...] = ()) -> dict[str, Any]:
    """One request, scored. `calls` collects the provider calls the engine reports during it."""
    ctx = context_for(case)
    head = HOUSES[case.house]()
    first_call = len(calls)
    started = time.monotonic()
    try:
        outcome = decide(head, case.request, thread, engine=engine, actor_id=ACTOR_ID, at=AT, check_id=CHECK_ID).to_dict()
    except AiError as exc:  # unavailable (provider failure, deadline): recorded, and a failure
        return {"case": case.number, "request": case.request, "error": f"{type(exc).__name__}: {exc}", "passed": False,
                "reason": "the engine was unavailable", "latency_s": round(time.monotonic() - started, 2), "calls": calls[first_call:]}
    latency = time.monotonic() - started
    result = score(case, outcome, ctx)
    return {
        "case": case.number,
        "request": case.request,
        "thread_position": len(thread) + 1,
        "outcome": outcome["outcome"],
        "explanation": outcome["explanation"],
        "steps": outcome["steps"],
        "unsupported": outcome["unsupported"],
        "no_change_reason": outcome["no_change_reason"],
        "attempts": [{"code": a["code"], "details": [d["code"] for d in a["details"]]} for a in outcome["attempts"]],
        "engine": outcome["engine"],
        "passed": result.passed,
        "reason": result.reason,
        "reading": result.reading,
        "claim_hits": claim_hits(outcome, case.request),
        "latency_s": round(latency, 2),
        "calls": calls[first_call:],
    }


def thread_entry(case: Case, result: dict[str, Any]) -> ThreadEntry:
    return ThreadEntry(case.request, result.get("outcome", "invalid"), result.get("explanation", ""), result.get("steps", []),
                       result.get("unsupported"), result.get("no_change_reason"))


def run_set(engine: Any, repeat: int, calls: list[dict[str, Any]], cases: tuple[Case, ...] = CASES,
            progress: Callable[[dict[str, Any]], None] = lambda r: None) -> list[dict[str, Any]]:
    """Every case `repeat` times; a follow-up (request 20) follows its request's answer in the same repetition."""
    results = []
    for repetition in range(1, repeat + 1):
        answers: dict[int, dict[str, Any]] = {}
        for case in cases:
            thread: tuple[ThreadEntry, ...] = ()
            if case.follows is not None:
                followed = next(c for c in CASES if c.number == case.follows)
                answer = answers.get(followed.number) or run_case(followed, engine, calls)
                thread = (thread_entry(followed, answer),)
            result = run_case(case, engine, calls, thread) | {"repetition": repetition}
            answers[case.number] = result
            results.append(result)
            progress(result)
    return results


def summarize(results: list[dict[str, Any]], repeat: int) -> dict[str, Any]:
    per_case = []
    for case in CASES:
        rows = [r for r in results if r["case"] == case.number]
        if not rows:
            continue
        per_case.append({
            "case": case.number,
            "request": case.request,
            "expected": case.expected,
            "passed": sum(r["passed"] for r in rows),
            "runs": len(rows),
            "outcomes": [r.get("outcome", "error") for r in rows],
            "readings": [r["reading"] for r in rows if r.get("reading")],
            "claim_hits": sum(len(r.get("claim_hits", [])) for r in rows),
            "median_latency_s": round(statistics.median(r["latency_s"] for r in rows), 2),
        })
    tokens = lambda key: sum(c.get(key) or 0 for r in results for c in r.get("calls", []))  # noqa: E731
    return {
        "cases": per_case,
        "totals": {
            "requests": len(results),
            "passed": sum(r["passed"] for r in results),
            "cases_passing_every_run": sum(c["passed"] == c["runs"] for c in per_case),
            "claim_hits": sum(c["claim_hits"] for c in per_case),
            "median_latency_s": round(statistics.median(r["latency_s"] for r in results), 2) if results else None,
            "provider_calls": sum(len(r.get("calls", [])) for r in results),
            "input_tokens": tokens("input_tokens"),
            "cache_creation_input_tokens": tokens("cache_creation_input_tokens"),
            "cache_read_input_tokens": tokens("cache_read_input_tokens"),
            "output_tokens": tokens("output_tokens"),
        },
    }


def commit_id() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True, cwd=REPO_ROOT).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def results_document(settings: AiSettings, engine: Any, results: list[dict[str, Any]], repeat: int, date: str) -> dict[str, Any]:
    identity = engine.identity
    return {
        "format": FORMAT,
        "provider": PROVIDERS.get(identity.engine),
        "model": settings.model if identity.engine in PROVIDERS else None,
        "engine": identity.engine,
        "engine_version": identity.version,
        "context_format": CONTEXT_FORMAT,
        "date": date,
        "commit": commit_id(),
        "repeat": repeat,
        "note": "TEST-004 §10 (D098, D124): reported, not gated. Every claim hit is read and judged in vs-03-traceability.md.",
        "summary": summarize(results, repeat),
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tests/evaluation/run.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--repeat", type=int, default=3, help="runs per request (D124: 3)")
    parser.add_argument("--out", type=Path, help="the results file (default: ../tests/evaluation/runs/<date>-<model>.json)")
    parser.add_argument("--cases", type=lambda s: [int(n) for n in s.split(",")], help="a comma-separated subset, e.g. 2,20")
    parser.add_argument("--engine", choices=["configured", "scripted"], default="configured", help="scripted: try the runner without a key")
    args = parser.parse_args(argv)

    try:
        settings = AiSettings(engine="scripted") if args.engine == "scripted" else AiSettings.from_env()
    except AiConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2
    calls: list[dict[str, Any]] = []
    options: dict[str, Any] = {}
    if settings.engine == "anthropic":

        def observe(response: Any, seconds: float) -> None:
            usage = response.usage
            calls.append({
                "seconds": round(seconds, 2), "model": response.model, "stop_reason": response.stop_reason,
                "input_tokens": usage.input_tokens, "cache_creation_input_tokens": usage.cache_creation_input_tokens,
                "cache_read_input_tokens": usage.cache_read_input_tokens, "output_tokens": usage.output_tokens,
            })

        options["on_response"] = observe
    engine = build_engine(settings, **options)
    if engine is None:
        print("No AI engine is configured: set HOMEDESIGN_AI_ENGINE=anthropic and HOMEDESIGN_AI_API_KEY (D103).", file=sys.stderr)
        return 2

    cases = tuple(c for c in CASES if args.cases is None or c.number in args.cases)
    date = datetime.date.today().isoformat()
    out = args.out or RUNS_DIR / f"{date}-{settings.model if settings.engine in PROVIDERS else settings.engine}.json"

    def progress(result: dict[str, Any]) -> None:
        mark = "pass" if result["passed"] else "FAIL"
        hits = len(result.get("claim_hits", []))
        print(f"[{result['repetition']}] {result['case']:>2} {mark} {result.get('outcome', 'error'):<9} {result['latency_s']:6.2f} s"
              f"{f'  claims: {hits}' if hits else ''}  {result['reason']}", flush=True)

    results = run_set(engine, args.repeat, calls, cases, progress)
    document = results_document(settings, engine, results, args.repeat, date)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    totals = document["summary"]["totals"]
    print(f"\n{totals['passed']} of {totals['requests']} passed; {totals['claim_hits']} claim hits to read; wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
