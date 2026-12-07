# D120 — VS-03 browser: "Ask again" prefills a follow-up

**Status:** Confirmed; implemented in VS-03 by [UI-005](../../implementation/tasks/UI-005.md) (2026-12-07)  
**Date:** 2026-12-07  
**Scope:** What the card of an out-of-date proposal (superseded by a head move) offers. Chosen as the recommendation of [UI-005](../../implementation/tasks/UI-005.md) §15 (proposal 6), within [D092](D092-vs03-applying-a-proposal.md) ("the user asks again"; never rebased) and [D110](D110-vs03-follow-ups-linear-threads.md).

## Decision

- The card says "Out of date: the project changed after this proposal was made. Ask again to get a proposal for the current project." Its steps and **Show result** stay; Approve and Reject are not offered.
- **Ask again** fills the request box with the same request text as a follow-up of this proposal (or of its thread's latest, when this one is no longer the latest) and focuses it. **Nothing is sent** until the user presses Send, optionally after editing.

## Rationale

- The common next step is one click away, while a request (and its cost with the adapter, and its count against the limit) is spent only on Send, as every other request.
- As a follow-up, the engine sees the thread and works on the current head (D110).

## Alternatives considered

- **One-click resend:** one click fewer, but a click that looks like a refresh would call the AI and count against the limit.
- **No button:** the user retypes or copies the request.
