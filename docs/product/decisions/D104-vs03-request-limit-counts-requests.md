# D104 — VS-03 the request limit counts requests, not provider calls

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** What [D095](D095-vs03-ai-engine.md)'s per-actor limit (30 requests per hour by default) counts, which [D097](D097-vs03-invalid-partial-unsupported.md) left to `AI-001`. Chosen as the recommendation of [AI-001](../../implementation/tasks/AI-001.md) §13 (proposal 3).

## Decision

- **One count per request that reaches the engine,** whatever its outcome (`proposal`, `no_change`, `invalid`, or a provider failure after the call) and however many repair attempts it took (at most 2, D097, so at most 3 provider calls).
- **Not counted:** a request refused before the engine is called (no engine configured, over a size bound, or already limited).
- **Kept in memory** per process, in a sliding one-hour window per actor, behind an interface that a shared limiter can replace when hosting is decided (open question 8).

## Rationale

- A user's allowance is predictable and does not shrink when the AI makes mistakes.
- The cost per request stays bounded (3 calls), so the hourly cost per actor is bounded too.

## Alternatives considered

- **Counting each provider call, repairs included:** closer to cost, but 30 per hour could mean as few as 10 requests.
