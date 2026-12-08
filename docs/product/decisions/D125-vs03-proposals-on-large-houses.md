# D125 — VS-03 proposals on large houses: reported, and a product question

**Status:** Confirmed; implemented ([TEST-004](../../implementation/tasks/TEST-004.md), VS-03, 2026-12-07: the reported lines in `test_budgets.py::test_large_house_proposal_times_are_reported`); the limitation and the open item are recorded in the roadmap  
**Date:** 2026-12-07  
**Scope:** How the server's time for proposals on the large named cases is treated, and what is done with the finding that such proposals can pass the 60 s deadline. Chosen as the recommendation of [TEST-004](../../implementation/tasks/TEST-004.md) §14 (item 13; measurements in §8.1 and §8.3).  
**Builds on:** [D063](D063-vs02-traceability-and-budgets.md) (the largest frame), [D090](D090-vs02b-budgets-and-named-wall-case.md) (the named wall case, and its reported, not gated, checks), [D092](D092-vs03-applying-a-proposal.md) (at most 20 steps), [D095](D095-vs03-ai-engine.md) (synchronous, a 60 s deadline, asynchronous proposals later), [D097](D097-vs03-invalid-partial-unsupported.md) (up to 2 repairs), and [D121](D121-vs03-proposal-server-time-ceilings.md) (the gated reference-house ceilings).

## Decision

- **Printed, never gated** (`reported, not gated`): the server's create, preview, views, and commit times of:
  - a 20-step proposal on D090's named wall case;
  - a multi-step proposal on D063's largest frame.
- **Recorded as a limitation** in the roadmap: on the large named cases, a proposal with many steps can take tens of seconds of server time per call. A request that needs repairs can pass the 60 s deadline, and then ends in `AI_UNAVAILABLE` after the provider was called and paid.
- **Raised as a product question** (an open item in the roadmap), for a task of its own. The options include:
  - a step cap that depends on the house's size;
  - asynchronous proposals (D095: "asynchronous proposals come with workers later");
  - a longer deadline.

  TEST-004 changes none of them.

## Measured (TEST-004 §8.1, local, one run each; CI is about 1.6–1.9× slower)

| House | Proposal | Create | Preview | Views | Commit |
|---|---|---|---|---|---|
| D090's named wall case | 20 × `SetOpening` | 14,558 ms | 18,673 ms | 20,173 ms | 15,341 ms |
| D063's largest frame | "Remove every window" (9 steps) | 4,486 ms | 4,961 ms | 4,725 ms | 5,182 ms |

A 20-step request with two repairs on the named wall case runs the steps three times (about 44 s locally). Adding three provider calls (AI-001 §10: about 14 s each for 19 steps) takes it past the 60 s deadline.

## Rationale

- Gating these cases at D063's 5 s would fail today. Their cost is a property of the product (each step regenerates the whole house), not a regression.
- The deadline finding affects what owners of large houses can ask for. That is a product decision with several possible answers, so it belongs in the roadmap's open items, not in a test task.

## Alternatives considered

- **Gate them at D063's 5 s:** fails today.
- **Leave the finding in the task file only:** it would be lost once TEST-004 is done.

## What this does not decide

- Which of the product options is taken, if any.
- The reference-house ceilings ([D121](D121-vs03-proposal-server-time-ceilings.md)).
