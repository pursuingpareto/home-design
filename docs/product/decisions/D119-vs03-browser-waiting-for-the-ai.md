# D119 — VS-03 browser: waiting for the AI without a cancel

**Status:** Confirmed; implemented in VS-03 by [UI-005](../../implementation/tasks/UI-005.md) (2026-12-07)  
**Date:** 2026-12-07  
**Scope:** What the browser does while a proposal request is in flight (up to 60 s, [D095](D095-vs03-ai-engine.md)). Chosen as the recommendation of [UI-005](../../implementation/tasks/UI-005.md) §15 (proposal 5).

## Decision

- **No cancel.** The request box is disabled and shows "Waiting for the AI… *n* s" (whole seconds since Send), with a note that changing the project meanwhile makes the proposal out of date. The list, other cards, the editors, and the views stay usable.
- **No client timeout shorter than the server's:** the server answers within its deadline with a record or 503.
- **Network failures are retried automatically with the same `request_key`** (up to 3 attempts in all, as commits are retried), so a stored request replays and is never paid for twice ([D109](D109-vs03-proposal-request-key.md)).
- After any other failure, **Try again** resends the same text with the same key.

## Rationale

- The server cannot be cancelled, so a cancel button would only stop the browser waiting while the request is still made, stored, and counted.
- Keeping the rest of the workspace usable avoids a 60 s block on every other task.

## Alternatives considered

- **A "Stop waiting" button:** frees the box sooner, at the cost of explaining that stopping does not stop the AI; the record would appear later.
- **Block the workspace** until the answer: nothing can make the proposal stale meanwhile, but a 60 s modal blocks everything.
