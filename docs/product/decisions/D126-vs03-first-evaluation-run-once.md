# D126 — VS-03 the first evaluation run: each request once

**Status:** Confirmed (the product owner's choice, 2026-12-08); recorded in [vs-03-traceability.md](../../implementation/acceptance-tests/vs-03-traceability.md#evaluation-runs) as run 1  
**Date:** 2026-12-08  
**Scope:** How many times each request ran in the first VS-03 evaluation run, which [D124](D124-vs03-evaluation-set.md) set at three.  
**Builds on:** D124 (the set, each request run 3 times), [D098](D098-vs03-ai-quality-acceptance.md) (reported, not gated; the bar set after the first run), and [D103](D103-vs03-live-key-in-development.md) (the product owner's opt-in key).

## Decision

- **The first evaluation run ran each of the 20 requests once** (`--repeat 1`), not three times, to save money. It is recorded as run 1 and meets AC3-11 ("The evaluation set has been run against the configured provider and its results recorded").
- This decides only the first run. D124 is otherwise unchanged.

## Consequences

- Run 1 shows no variance between runs: each request's result is a single sample, so "20 of 20" is one pass per request, not a rate. D124's reason for three runs (AI-001 §10 saw one request answered once as `no_change` and once as a proposal) still applies.
- **Measured cost:** run 1 used 22 provider calls and cost about $0.76 at list prices (2,499 input, 64,425 cache-write, 734,280 cache-read, and 6,614 output tokens; $4 / $20 per million, cache writes at 1.25× and reads at 0.1× the input price). That is far below D124's estimate ("likely under $10"), because nearly every call read the context from the prompt cache. A three-run set would cost about $2.30 at the same rates.

## Alternatives considered

- **Three runs per request, as D124 set:** about three times the cost (measured afterwards at about $2.30 in all), and a view of variance.
- **Recording the run without a decision:** it would have silently changed D124.

## What this does not decide

- The acceptance bar (D098), which the product owner sets after this run as a decision of its own.
- How many runs later evaluation runs use.
