# D093 — VS-03 proposal records, lifecycle, and follow-up requests

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** What is stored about a request and its proposal, its lifecycle, and how follow-up requests work. Chosen as the recommendation of the [VS-03 scope proposal](../../implementation/acceptance-tests/vs-03.md) §9 (proposal 3), within [D091](D091-vs03-slice-boundary.md) and [D092](D092-vs03-applying-a-proposal.md).  
**Refined by:** [D105](D105-vs03-ai-size-bounds.md) (2026-12-06): a thread holds at most 10 proposals; [D110](D110-vs03-follow-ups-linear-threads.md) (2026-12-07): threads are linear, a follow-up names the latest proposal of its thread whatever its status, and only a followed proposal with no event becomes superseded. The audit of requests and decisions is these records and events ([D112](D112-vs03-audit-of-requests-and-decisions.md)).

## Decision

- **A stored, immutable proposal record per request.** It holds:
  - the project, the requesting actor, and the base revision;
  - the request text;
  - the engine and its version (for an LLM adapter, the provider and model name);
  - the outcome: `proposal`, `no_change`, or `invalid` (proposal 7);
  - the explanation and the steps (which [D092](D092-vs03-applying-a-proposal.md)'s `ApplyProposal` reads);
  - the errors of any repair attempts, and timestamps.

  Records are append-only, as revisions and operations are (D026). They are project data outside the snapshot, in a new database migration.
- **Lifecycle as append-only events:** `open`, then `applied` (with the revision it produced), `rejected` (by the user), or `superseded`. A proposal is superseded when the head moves or a follow-up replaces it. Once the head moves, an open proposal can no longer be applied (`REVISION_CONFLICT`), and the list shows it as superseded.
- **Follow-up requests in threads.** A request may name the proposal it follows. The engine then sees that thread's earlier requests, explanations, and steps, and nothing from other threads. A follow-up creates a new proposal, and the earlier one becomes superseded. There is no free chat history beyond threads.
- **Routes** (specified in the design document, routine item 13):
  - create a proposal from a request;
  - list a project's proposals;
  - read one;
  - reject one.

  Applying is the existing commit route with `ApplyProposal` and its preview token.
- **Access:** proposal records belong to the project and follow its access rule (owner-only, D050).
- **Retention:** request text is project content, kept with the project. It cannot be deleted while records are append-only. Retention and deletion are left to open question 8, and the design document says so.

## Rationale

- Principle 6 (traceability): an applied proposal is tied to the request, the inputs the engine saw, the engine and its version, and the revision it produced.
- Rejected and invalid proposals are kept too, so the engine's track record can be audited and the evaluation set (proposal 8) can draw on real requests.
- Threads give follow-ups ("smaller, please") the context they need while keeping each proposal's inputs explainable and small.
- An open proposal survives a reload, and `ApplyProposal` reads steps the server stored, not steps a client sent ([D092](D092-vs03-applying-a-proposal.md)).

## Alternatives considered

- **Stateless proposals, like previews (D047):** nothing stored until applied. Cheaper with nothing to retain, but rejected and invalid proposals leave no record, the engine's track record cannot be audited, and a reload loses the open proposal; it also conflicts with D092's stored steps.
- **A free conversation per project:** every earlier request informs the next. Closer to a chat assistant, but harder to explain which inputs produced a proposal, and larger engine inputs.
- **Storing no request text:** less sensitive data, but a proposal could not be traced to what the user asked for.

## What this does not decide

What the user sees before approving (proposal 4), the engine and its provider (proposal 5), what the engine sees beyond the thread (proposal 6), and the outcomes of invalid and unsupported requests (proposal 7). Retention and deletion of request text stay with open question 8.
