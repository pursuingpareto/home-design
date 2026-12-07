# D095 — VS-03 AI engine: provider-neutral interface, scripted engine, one LLM adapter

**Status:** Confirmed. The provider and model were named in [D102](D102-vs03-llm-provider-and-model.md) and live-key use in development in [D103](D103-vs03-live-key-in-development.md) (2026-12-06). For the Anthropic adapter, the structured output's constraint is narrowed by [D107](D107-vs03-reply-schema-envelope-and-step-type.md). "Off unless configured" is refined by [D111](D111-vs03-ai-unavailable-create-only.md) (2026-12-07): only the create route returns `AI_UNAVAILABLE`, and `GET /api/v1/ai` reports availability  
**Date:** 2026-12-06  
**Scope:** How the server gets proposals from natural language, and what happens when the AI is not available. Chosen as the recommendation of the [VS-03 scope proposal](../../implementation/acceptance-tests/vs-03.md) §11 (proposal 5), within [D091](D091-vs03-slice-boundary.md)–[D094](D094-vs03-inspecting-a-proposal.md).

## Decision

- **A provider-neutral `ProposalEngine` interface** in the `ai` module (overview.md: "provider-neutral AI integration"). Given the request, the model context (proposal 6), and the thread ([D093](D093-vs03-proposal-records.md)), it returns an explanation and command envelopes, or a "no change" answer. Only adapters know a provider.
- **Two engines in VS-03:**
  - **A scripted engine:** deterministic and offline, mapping a fixed set of requests to fixed outputs, including invalid and unsupported ones. It runs in every test, in CI, in the e2e tests, and in local development without a key.
  - **One LLM adapter** for a provider and model the product owner names. It uses the provider's structured or tool-calling output, constrained to the exported command schema (`commands.v1.schema.json`, D028). Its key comes from server configuration and is never logged or returned, as the preview key is (D047).
- **Off unless configured.** With no adapter configured, the proposal routes return a stable error (working name `AI_UNAVAILABLE`, HTTP 503), and the browser hides or disables the panel; everything else works. A provider outage or timeout returns the same code, and nothing is stored as a proposal.
- **Synchronous, with a timeout.** The create route waits for the engine, with a server-side timeout (60 s) and no job queue, as artifacts are derived synchronously today (ART-001). Asynchronous proposals come with workers later.
- **No live provider in CI.** CI has no key; the LLM adapter is tested against recorded provider responses. Live runs are the evaluation (proposal 8).
- **Cost control:** a configurable per-actor limit on proposal requests per hour (default 30). D050 deferred rate limiting in general; this limit exists because each request costs money.

## Rationale

- AGENTS.md principle 5 and overview.md require AI integrations to be replaceable behind clear interfaces. A second adapter (another provider, or a self-hosted open-weights model) can be added later without changing the proposal workflow.
- The scripted engine keeps every test and CI run deterministic and free; the non-deterministic part is isolated in one adapter (vs-03.md §5).
- "Off unless configured" means the AI is an optional dependency: the product works without a key or during a provider outage.
- Synchronous requests match how the server works today and avoid introducing workers in this slice.

## Alternatives considered

- **Scripted engine only in VS-03:** fully deterministic and free, but the slice would prove the approval workflow and not natural language.
- **A provider built in directly, without the interface:** less code now, but it breaks "replaceable behind clear interfaces".
- **A self-hosted open-weights model:** no project data leaves the operator's infrastructure, a pinned model, and decoding that can be held to the command schema. But it requires a hosting decision that open question 8 has not made (GPU hardware and its operation), and its quality on long inputs and multi-step plans is unmeasured. It remains a possible second adapter, compared through the evaluation set (proposal 8).

## Formerly open (settled 2026-12-06)

- **The provider and model** the LLM adapter targets: Anthropic, Claude Opus 5.5 ([D102](D102-vs03-llm-provider-and-model.md)).
- **Whether local development may use a live key:** yes, opt-in and outside CI ([D103](D103-vs03-live-key-in-development.md)).

## What this does not decide

What the engine receives (proposal 6), how invalid output is repaired or reported (proposal 7), and how the engine's quality is accepted (proposal 8).
