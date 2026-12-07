# D107 — VS-03 the adapter's reply schema constrains the envelope and each step's type

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** How the LLM adapter constrains Claude's replies. Decided by the product owner while implementing [AI-001](../../implementation/tasks/AI-001.md), after the live API refused the schema that [D102](D102-vs03-llm-provider-and-model.md) and AI-001 §7.2 describe.  
**Amends:** [D102](D102-vs03-llm-provider-and-model.md) ("the reply is constrained to a schema derived from `PROPOSAL_STEP_ADAPTER`") and, for the Anthropic adapter, [D095](D095-vs03-ai-engine.md) ("constrained to the exported command schema").

## Finding

With the official SDK's rewrite (`oneOf` to `anyOf`, no `discriminator`), the Anthropic API refuses AI-001's reply schema with HTTP 400, "The compiled grammar is too large, which would cause performance issues." Measured on 2026-12-06 with Claude Opus 5.5:

- the reply envelope with the whole step schema: refused, also without titles and descriptions, and also with plain UUID strings in place of step references;
- the envelope with any 10 or more of the 12 step types: refused; with 8 or 9 of them: accepted;
- the envelope with each step as `{type, args}`, `type` an enum of the 12 and `args` a string: accepted.

## Decision

- **The structured output fixes the reply's shape and each step's type.** The schema is AI-001 §4.1's reply (`explanation`, `steps`, `unsupported`, `no_change_reason`), each step `{"type": <one of the 12 step types>, "args": <string>}`. The enum is derived from `PROPOSAL_STEP_ADAPTER`, so it cannot drift from the parser (D028).
- **Each step's `args` is the arguments object as JSON text.** The adapter decodes it into the object before `decide` sees the reply; nothing else changes. An `args` text that does not decode to an object stays a string, which `run_steps` reports as `WRONG_TYPE` at `steps[k].args`, and the engine repairs it (D097).
- **The full step schema stays in the prompt's step catalog** (D096), so the model still sees every argument and its type.
- **Nothing else changes:** `run_steps` checks every step exactly as before, and a proposal is still what `run_steps` accepted, unadjusted.

## Rationale

- One provider call per attempt, with the reply's shape guaranteed, for all 12 step types.
- The provider's constraint was always a help, never the authority (D102): `run_steps` is the only validity check.

## Alternatives considered

- **No structured output** (the prompt alone asks for JSON): simplest, but even the reply envelope is unconstrained, so more replies would be malformed and need repair.
- **Two calls per attempt** (first ask which step types are needed, then send a schema with only those): keeps per-step constraints, at about twice the latency and cost.

## What this does not decide

Whether a later API or SDK version accepts the whole schema; the adapter can go back to it then, as a reviewed change with new recordings.
