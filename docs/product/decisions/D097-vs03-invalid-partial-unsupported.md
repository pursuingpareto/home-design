# D097 — VS-03 invalid, partial, and unsupported requests

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** What happens when the engine's commands do not validate, when only part of a request is supported, and when none of it is. Chosen as the recommendation of the [VS-03 scope proposal](../../implementation/acceptance-tests/vs-03.md) §13 (proposal 7), within [D091](D091-vs03-slice-boundary.md)–[D096](D096-vs03-what-the-ai-sees.md).

## Decision

- **Bounded repair.** When a proposal's steps fail parsing or validation, the server returns the structured errors (paths, codes, and messages, interfaces.md §7) to the engine and asks again, up to **2 repair attempts**. Each attempt's errors are stored with the proposal ([D093](D093-vs03-proposal-records.md)).
- **Invalid after repair:** the outcome is `invalid`, shown as "the AI could not produce a valid change", with the last errors in words. An invalid proposal is never offered for approval.
- **Partial:** a request with supported and unsupported parts (for example, "add a window and a bathroom") gets a proposal for the supported part. The proposal record keeps the unsupported part as a separate field, and the browser shows it as a notice, not only in the explanation.
- **Unsupported:** a request with no supported change gets the outcome `no_change` with the reason (for example, "rooms are not part of the model yet"). An approximation is never presented as the request (principle 3).
- **Never silently adjusted:** the server never changes a step's values to make it fit: no clamping to supported ranges and no moving openings, as D069 forbids for frame edits.

## Rationale

- Ordinary requests hit the range and fit rules (measured on Reference House 001 v3: "90 feet wide" fails with `OUT_OF_SUPPORTED_RANGE`, D032; a window 0.3 m from a post fails with `OPENING_CROSSES_BRACE`, D076). The structured errors say exactly what to correct, so a bounded repair turns many of them into valid proposals at a bounded cost.
- Principle 3 (do not silently redesign) and principle 5 (validated proposals): what the user approves is always valid and always what was asked for, or says which part was not done.
- A separate field for the unsupported part keeps a partial answer from being mistaken for a complete one.

## Alternatives considered

- **No repair:** the first invalid output is the answer. Cheaper and simpler, but ordinary requests often fail on rules the errors make easy to correct.
- **Offering the valid steps of an invalid proposal:** later steps may depend on the failed one, and the result is something nobody asked for.
- **Asking a clarifying question instead of proposing:** closer to a conversation, but it needs the assistant mode that [D091](D091-vs03-slice-boundary.md) leaves out of VS-03.

## What this does not decide

The wording of the messages (set in the UI task file), the format of the errors sent back to the engine (the design document, routine item 13), and whether repair attempts count against the per-actor limit ([D095](D095-vs03-ai-engine.md); settled by [D104](D104-vs03-request-limit-counts-requests.md): they do not, the limit counts requests).
