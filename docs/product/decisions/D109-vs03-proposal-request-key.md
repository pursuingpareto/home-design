# D109 — VS-03 retries and the proposal ID: a client-chosen request key

**Status:** Confirmed  
**Date:** 2026-12-07  
**Scope:** How a retried request to create a proposal is recognized, and how a proposal's ID is chosen. Chosen as the recommendation of [API-002](../../implementation/tasks/API-002.md) §17 (proposal 1), within [D041](D041-deterministic-id-minting.md), [D093](D093-vs03-proposal-records.md), [D095](D095-vs03-ai-engine.md), and [D104](D104-vs03-request-limit-counts-requests.md).

## Decision

- **The create body carries a `request_key`:** a canonical UUID the client chooses, an idempotency key scoped to the project and the actor, as `command_id` is for commands (interfaces.md §2).
- **The proposal ID is minted from it:** `proposal_id = mint("proposal", project_id, actor_id, request_key, None)` ([D041](D041-deterministic-id-minting.md)). The same request always names the same proposal.
- **A retry** with the same key and the same body returns the stored record (HTTP 200, `replayed: true`), without calling the engine and without counting against the request limit. The same key with another body is `IDEMPOTENCY_CONFLICT` (409).
- **Only a stored record reserves its key.** A request refused with 422, 429, or 503 stores nothing ([D095](D095-vs03-ai-engine.md)), so a retry under the same key runs again, as a rejected commit does not reserve its `command_id`.
- **Concurrent duplicates:** two requests with one key may both reach the engine; the second to store returns the first's record. Both count against the limit, because both reached the engine ([D104](D104-vs03-request-limit-counts-requests.md)).

## Rationale

- Each request costs money and takes seconds; a client that loses a response must be able to retry without paying for, storing, and counting a second proposal.
- It follows the API's existing idempotency pattern, and deterministic proposal IDs let the golden scenario pin its proposals ([vs-03.md](../../implementation/acceptance-tests/vs-03.md) §17) without an injected ID factory.

## Alternatives considered

- **A random server-chosen ID with no key:** a simpler body, but a retry makes and pays for a second proposal, and tests need an ID factory.
- **A server-side reservation before the engine is called:** no double call even for concurrent duplicates, but it adds a mutable "pending" state to append-only records, and a crash leaves pending rows.
