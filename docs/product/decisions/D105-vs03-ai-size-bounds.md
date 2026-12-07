# D105 — VS-03 size bounds on what goes to and comes from the AI

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** Bounds on request text, engine replies, and threads. Chosen as the recommendation of [AI-001](../../implementation/tasks/AI-001.md) §13 (proposal 4), within [D093](D093-vs03-proposal-records.md), [D095](D095-vs03-ai-engine.md), and vs-03.md item 15.  
**Refines:** [D093](D093-vs03-proposal-records.md) (a thread holds at most 10 proposals).

## Decision

| Bound | Value | When exceeded |
|---|---|---|
| Request text | 2,000 characters | refused before the engine is called |
| Thread | 10 proposals | a follow-up to the 10th is refused ("start a new request") |
| Explanation | 2,000 characters | a failed attempt, repaired (D097); never truncated |
| Unsupported part; no-change reason | 1,000 characters each | a failed attempt at that field |
| Steps | 20 ([D092](D092-vs03-applying-a-proposal.md)) | unchanged: `PROPOSAL_STEP_COUNT`, a failed attempt |

The engine sees the whole thread, as D093 says; the bound limits its length rather than hiding earlier entries.

## Rationale

- Proposal bodies fall under D063's per-payload ceilings (vs-03.md item 15), and each engine call costs money (D095).
- At these bounds a full thread adds at most about 80 kB to the 54,478-byte context of Reference House 001 v3 (AI-001 §8.4, §10).
- Nothing the engine writes is truncated, in keeping with D097's "never silently adjusted".

## Alternatives considered

- **No bounds beyond the API's body limit:** simpler, but unbounded cost per request.
- **Sending only a thread's latest 10 entries:** conversations continue, but the engine no longer sees every earlier request (against D093).
