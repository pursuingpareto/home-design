# D091 — VS-03 slice boundary: collaborator proposals with approval

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** What VS-03 delivers, and what waits for a later slice. Chosen as Option 1 of the [VS-03 scope proposal](../../implementation/acceptance-tests/vs-03.md) §4 (proposal 1), within D012 (AI collaborator default) and principle 5 (human control).

## Decision

VS-03 delivers D012's **collaborator mode** end to end on the model VS-02b left:

- **A. Proposals from a request:** a user types a request, and the AI answers with one proposal: an ordered list of typed commands from the existing command set, an explanation, and the server's preview of their combined effect. A request the commands cannot express gets a "no change" answer that says why ("not supported yet").
- **B. Approval workflow:** the user approves or rejects a proposal. An approved proposal is applied atomically as one revision, which one undo reverts.
- **C. Proposal records:** every request, proposal, and decision is recorded, and each applied proposal is linked to the revision it produced.

**Not in VS-03:**

- **Assistant answers** (D012's assistant mode: questions answered in words, with no proposed change). They need their own grounding rules and tests and wait for a later slice.
- **Goals as structured requirements** (workflows.md, step 2). No artifact or analysis reads them until VS-04, so they are designed with VS-04's comparisons.
- **The generative designer mode** (FR-09, D016), which is VS-04's "alternatives".
- **New model kinds.** A proposal can only do what the editing commands already do, so the snapshot schema stays at version 3.

**Unchanged:** AI changes pass through the same typed commands, validation, classification, and transaction as manual edits (building-model.md §1, workflows.md). The AI has no persistence access (interfaces.md §1). Every output stays preliminary (AC-08), and an AI explanation is not an analysis.

## Rationale

- It delivers principle 5 ("explicit proposals, inspectable, reversible, and subject to validation") and D012's default mode with no new model kinds.
- Every request it can serve is one the editors already serve, so validation, preview, impact, and undo already exist; the new work is the request, the proposal, the approval, and the record.
- The server computes a proposal's effect, so what the user approves is checked by deterministic code, not by the AI's text.
- **The cost:** the AI can only do what the 12 editing commands do. Requests such as "add a bathroom" or "make it L-shaped" get a clear "not supported yet", which is honest but limits the demonstration.

## Alternatives considered

- **Option 2, collaborator and assistant:** Option 1 plus answers in words. More useful for a homeowner's first questions, but free-text answers about engineering-adjacent facts need grounding rules and a larger testing effort than proposals, whose effect the server computes.
- **Option 3, single-command proposals:** reuses preview and commit unchanged, but ordinary requests need several commands ("remove every window" is 19 steps on Reference House 001 v3), so the user would approve them one at a time, with intermediate revisions the AI did not intend.
- **Option 4, goals to proposals:** Option 1 plus goals as records. Nothing reads goals until VS-04, so they would be stored but not used.

## What this does not decide

How a proposal of several commands is applied, proposal records and follow-up requests, inspection before approval, the AI engine and provider, what the AI sees, invalid and unsupported requests, and how the AI's quality is accepted. These are proposals 2–8 of the VS-03 scope proposal; the routine items 9–15 follow from earlier decisions.
