# D103 — VS-03 a live provider key in development: opt-in, outside CI

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** Whether local development may use a live provider key, which [D095](D095-vs03-ai-engine.md) left to the product owner. Chosen as the recommendation of [AI-001](../../implementation/tasks/AI-001.md) §13 (proposal 2).

## Decision

- **Opt-in:** a developer may set `HOMEDESIGN_AI_ENGINE=anthropic` and `HOMEDESIGN_AI_API_KEY` in their own shell or a git-ignored file. The default stays `none`, and the scripted engine serves keyless development.
- **Uses:** recording the adapter's test responses (redacted: no key, no account identifiers), measuring the provider's latency and token counts, and trying requests with the developer runner (AI-001 §9.3).
- **The key** belongs to the product owner's account, with a spending limit set at the provider. It is never committed, logged, or returned.
- **CI and every automated test stay keyless** ([D095](D095-vs03-ai-engine.md)): the adapter is tested against the recordings.

## Rationale

- Recordings captured from the real API match real responses; hand-written ones may not.
- Latency and token counts can be measured before `TEST-004`'s evaluation, so the 60 s deadline and the costs are checked early.

## Alternatives considered

- **Scripted engine only** until the first evaluation run: no spending and no key handling, but hand-written recordings and no latency measurement until then.

## What this does not decide

Who runs the evaluation set and when (`TEST-004`, [D098](D098-vs03-ai-quality-acceptance.md)).
