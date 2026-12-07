# D116 — VS-03 browser: a proposal is reviewed inline, in its card

**Status:** Confirmed; implemented in VS-03 by [UI-005](../../implementation/tasks/UI-005.md) (2026-12-07)  
**Date:** 2026-12-07  
**Scope:** Where the browser reviews and approves a proposal. Chosen as the recommendation of [UI-005](../../implementation/tasks/UI-005.md) §15 (proposal 2), within [D094](D094-vs03-inspecting-a-proposal.md) ("the server's impact, in the existing confirmation dialog's form") and vs-03.md routine item 14 ("review in the confirmation dialog pattern").

## Decision

- **Opening an open proposal's card previews `ApplyProposal` at once** and shows the impact under the steps, with **the same content as the confirmation dialog**: the classification, the field changes, the member, connection, wall, and wall framing counts, the "Updates … Unchanged" line, [D088](D088-vs02b-removed-openings-warning.md)'s removed-openings block, and the warnings. The content is shared by the dialog and the card, so both show it identically.
- **Approve** (the dialog's Confirm) and **Reject** are at the end of the card, not in a modal, so the views stay visible while deciding.
- Approval keeps the editors' flow rules: the preview token, the same `command_id` on retries, expired tokens refreshed and confirmed again, conflicts reloaded ([D047](D047-stateless-preview-tokens.md), UI-001 §5).
- **The editors keep the modal dialog** unchanged.

## Rationale

- The modal covers the middle of the views, so before and after could be compared only by closing and reopening it.
- Reusing the dialog's content keeps a proposal and a manual edit reviewed the same way (D094).

## Alternatives considered

- **The modal dialog, behind a Review button:** one review pattern everywhere, but the views are hidden while deciding.
- **A non-modal dialog beside the views:** keeps the dialog's frame, but needs its own placement rules on narrow windows.

## What this does not decide

The messages for review errors and the approve, reject, and undo details (UI-005 §7, routine).
