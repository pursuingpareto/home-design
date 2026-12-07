# D112 — VS-03 the audit of proposal requests and decisions

**Status:** Confirmed  
**Date:** 2026-12-07  
**Scope:** What "the audit log also records proposal requests and decisions" means ([vs-03.md](../../implementation/acceptance-tests/vs-03.md) item 11 and AC3-06), given that MODEL-004's audit log is the `operations` table, one row per commit attempt. Chosen as the recommendation of [API-002](../../implementation/tasks/API-002.md) §17 (proposal 4).

## Decision

- **The proposal records and their events are the audit of requests and decisions.** Every request the engine answers is an append-only record (actor, request text, base revision, engine and version, outcome, attempts, times, [D093](D093-vs03-proposal-records.md)). Every decision is an append-only event: `rejected` (with its actor and time), `superseded` (with the follow-up, [D110](D110-vs03-follow-ups-linear-threads.md)), or `applied`, which is also the `committed` operation, now naming the proposal (`operations.proposal_id`).
- **`operations` keeps its meaning:** one row per commit attempt.
- **A request refused before or by the engine** (401, 404, 415, 422, 429, 503) leaves no record, only a log line without project content, as [D095](D095-vs03-ai-engine.md) says for a provider failure.
- **The project's audit trail** is `operations`, `proposals`, and `proposal_events`, all append-only (D026); interfaces.md §8 and building-model.md §7 say so.

## Rationale

- The records already hold everything an audit row would, append-only, and are readable per project in order; rows in `operations` would duplicate them without a command, revision, or classification.
- Replay, the history, and idempotency read `operations` as commit attempts; keeping it so leaves them unchanged.

## Alternatives considered

- **Rows in `operations` for each request and each reject:** one log to read, but rows without a command, revision, or classification, a new meaning for `command_type`, and every reader of `operations` must skip them.
- **Also recording refused requests** (503 and 429) as records with their own outcome: a complete trail of every request, against D095's "nothing is stored as a proposal", with records that hold nothing the engine produced.
