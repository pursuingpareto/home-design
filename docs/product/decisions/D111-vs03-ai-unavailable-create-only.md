# D111 — VS-03 without an engine: only creating a proposal is unavailable; an AI status route

**Status:** Confirmed. The browser's part ("hides the panel") is refined by [D118](D118-vs03-browser-ai-off.md) (2026-12-07): the request box is hidden, and stored proposals stay reviewable in the panel.  
**Date:** 2026-12-07  
**Scope:** Which proposal routes return `AI_UNAVAILABLE` when no engine is configured or the provider fails, and how the browser learns whether the AI is available and which provider it uses. Chosen as the recommendation of [API-002](../../implementation/tasks/API-002.md) §17 (proposal 3).  
**Refines:** [D095](D095-vs03-ai-engine.md) ("the proposal routes return a stable error … `AI_UNAVAILABLE`") and [vs-03.md](../../implementation/acceptance-tests/vs-03.md) AC3-08 ("proposal routes return `AI_UNAVAILABLE`"), which are read as "the route that asks the AI".

## Decision

- **Only the create route needs the engine.** It returns `AI_UNAVAILABLE` (HTTP 503) when no engine is configured, the provider fails, or the 60 s deadline passes; nothing is stored ([D095](D095-vs03-ai-engine.md)).
- **Everything else works from stored records,** whatever the AI configuration: listing, reading, and rejecting proposals, their candidate views ([D094](D094-vs03-inspecting-a-proposal.md)), and previewing and committing `ApplyProposal`. The history's links to proposals keep working.
- **An AI status route,** `GET /api/v1/ai`, authenticated and not tied to a project, returns `{available, engine, provider, model, requests_per_hour}`: `available: false` (the rest null) when the AI is off; `engine: "scripted"` with no provider (nothing leaves the server); `engine: "anthropic"`, `provider: "Anthropic"`, and the configured model for the adapter. The browser hides or disables the panel when the AI is unavailable, and names the provider in the disclosure ([D096](D096-vs03-what-the-ai-sees.md)).

## Rationale

- D095's purpose is that the AI is an optional dependency and "everything else works". Stored proposals are records, not AI calls; refusing to show them during an outage would hide a pending review and break the history's links.
- The browser needs to know before the first request whether to show the panel, and the disclosure must name the provider the server actually uses, which is configuration (`HOMEDESIGN_AI_MODEL`, [D102](D102-vs03-llm-provider-and-model.md)).

## Alternatives considered

- **Every proposal route returns 503** (AC3-08 read literally): stored proposals cannot be read, rejected, or applied while the AI is off, and the history's links fail. A status route would still be needed.
- **No status route:** the browser learns from a 503 on its first request, and the provider's name is fixed in the frontend, where it can drift from the configuration.
