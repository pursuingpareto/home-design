# D110 — VS-03 follow-ups: linear threads, following the latest proposal

**Status:** Confirmed  
**Date:** 2026-12-07  
**Scope:** Which proposals a follow-up request may follow, and what happens to the followed proposal. Chosen as the recommendation of [API-002](../../implementation/tasks/API-002.md) §17 (proposal 2).  
**Refines:** [D093](D093-vs03-proposal-records.md) ("A follow-up creates a new proposal, and the earlier one becomes superseded"), within [D105](D105-vs03-ai-size-bounds.md) (a thread holds at most 10 proposals).

## Decision

- **Threads are linear.** A follow-up names the **latest** proposal of its thread. Naming an earlier one is refused (`PROPOSAL_NOT_LATEST`, HTTP 422), and nothing is stored.
- **Any outcome and status may be followed:** a `proposal` that is open, applied, rejected, or superseded, and a `no_change` or `invalid` answer. For example: "try 72 feet instead" after an `invalid` answer, "no, the south wall" after a rejection, "now also widen the windows" after applying.
- **The engine works on the current head,** with the thread's earlier requests, explanations, and steps as context ([D093](D093-vs03-proposal-records.md)).
- **Superseding:** a followed proposal with no event (open, or superseded by a head move) gets a `superseded` event naming the follow-up. An applied or rejected proposal keeps its status; `no_change` and `invalid` answers have no lifecycle.
- **Bounds and references:** the follow-up of the 10th proposal is refused before the engine is called ([D105](D105-vs03-ai-size-bounds.md)); an unknown proposal, or one of another project, is `DANGLING_REFERENCE`. If two follow-ups of one proposal race, the second stores nothing (`PROPOSAL_NOT_LATEST`).

## Rationale

- One line per thread makes "the thread the engine sees" unambiguous and D105's bound a count of one line.
- Following any outcome keeps the context D093 gives follow-ups where users most need it: after an answer they did not want, and after applying a change they want to build on.

## Alternatives considered

- **Only open proposals may be followed:** a follow-up always supersedes something, but retrying after an `invalid` answer, or building on an applied proposal, would need a new thread and lose its context.
- **Branching threads:** any earlier proposal may be followed, and the engine sees the path to it. More flexible, but the thread and D105's bound must be defined per path, and a tree is harder to show.
