# D099 — VS-03 how `ApplyProposal` reads a proposal's steps

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** How the composite command of [D092](D092-vs03-applying-a-proposal.md) reads a proposal's stored steps, given that proposal records ([D093](D093-vs03-proposal-records.md)) are stored by a later task (`API-002`). Chosen as the recommendation of [MODEL-007](../../implementation/tasks/MODEL-007.md) §4 (proposal 1).

## Decision

- **A pure model function.** `propose(base, command, *, actor_id, at, target=None, proposal=None)` takes the proposal as an input, as it takes the undo target ([D044](D044-undo-to-revision.md)). The input is a read model, `ProposalInput {proposal_id, project_id, base_revision_id, is_open, steps}`, built by whoever loaded the record. Every `ApplyProposal` check runs inside `propose`, which stays free of I/O.
- **A step source in `project`.** A protocol, `ProposalSource.get(tx, project_id, proposal_id) -> ProposalInput | None`, is injected into `ProjectService`. The service reads the proposal inside the same transaction as the head (preview) or the locked project row (commit). `is_open` is true when the record's outcome is `proposal` and no `applied`, `rejected`, or follow-up `superseded` event exists (D093).
- **MODEL-007 ships** the protocol, an in-memory source for tests, and a default of no source. With no source, every `ApplyProposal` is `DANGLING_REFERENCE` at `args.proposal_id`, which is true on `main` until proposals can be stored.
- **`API-002` ships** the store-backed source over its migration, wires it into the application, and appends the `applied` event in the commit transaction.
- **MODEL-007 merges on its own.** Until `API-002`, `main` carries a command that no proposal can satisfy; the roadmap's limitations say so.

## Rationale

- D092 requires `propose()` to stay pure and the steps to be read as the undo target is read; a proposal input does exactly that.
- An interface keeps the record's storage with the task that owns it (D093, `API-002`) and lets MODEL-007 be tested completely, and reviewed and merged first, without that table.
- Reading in the same transaction keeps the proposal's state consistent with the head that the command is checked against.

## Alternatives considered

- **One branch with `API-002`:** no dormant command on `main`, but `API-002` depends on `AI-001` too, so the branch would carry three tasks.
- **A minimal proposals table in MODEL-007:** the command works on `main` sooner, but D093's record would be split across two tasks and two migrations.
- **Keeping `ApplyProposal` out of the public parser until `API-002`:** no dormant command in the schema, but the schema export, a MODEL-007 deliverable, would move to `API-002`.

## What this does not decide

How errors name the failing step and whether a step may use a record an earlier step created (MODEL-007 §13, items 2 and 3); the proposal record's storage, routes, and events (`API-002`).
