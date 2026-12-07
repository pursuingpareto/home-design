# D102 — VS-03 LLM adapter: Anthropic, Claude Opus 5.5

**Status:** Confirmed. Amended by [D107](D107-vs03-reply-schema-envelope-and-step-type.md) (2026-12-06): the structured output constrains the reply's shape and each step's type; each step's args are JSON text  
**Date:** 2026-12-06  
**Scope:** The provider and model that VS-03's one LLM adapter targets, which [D095](D095-vs03-ai-engine.md) left to the product owner. Chosen as the recommendation of [AI-001](../../implementation/tasks/AI-001.md) §13 (proposal 1).

## Decision

- **Provider:** Anthropic, through the official `anthropic` Python SDK, pinned in `backend/pyproject.toml` and `uv.lock`.
- **Model:** Claude Opus 5.5 (`claude-opus-5-5`), the default of `HOMEDESIGN_AI_MODEL`. The model is a configuration value, so another Anthropic model (for example Claude Sonnet 5.5, `claude-sonnet-5-5`) can be compared through the evaluation set ([D098](D098-vs03-ai-quality-acceptance.md)) and adopted without code changes.
- **Structured output:** the reply is constrained to a schema derived from `PROPOSAL_STEP_ADAPTER` and rewritten into the provider's dialect (`oneOf` to `anyOf`, no `discriminator`). The server re-checks every step with `run_steps`, so the provider's constraint is never the authority (AI-001 §7.2).
- **Refusals:** a refused request is `no_change` with a fixed reason. No fallback to another model, so each record names the one model that answered ([D093](D093-vs03-proposal-records.md)).

## Rationale

- Its structured outputs accept the step schema after a small rewrite; the context (54,478 bytes on Reference House 001 v3, AI-001 §10) fits easily; prompt caching can reuse the static prefix.
- The interface stays provider-neutral ([D095](D095-vs03-ai-engine.md)): a second adapter can be added later.
- The recommendation was drafted by an Anthropic model, and the draft said so.

## Alternatives considered

- **Claude Sonnet 5.5:** half the price; quality to be compared in the evaluation set.
- **OpenAI or Google models** with JSON-schema structured output (not checked in the draft).
- **A self-hosted open-weights model:** needs a hosting decision (open question 8).

## What this does not decide

Data retention at the provider (open question 8), and the acceptance bar for the model's quality (D098: after the first evaluation run).
