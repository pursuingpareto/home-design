# D118 — VS-03 browser: when the AI is off, stored proposals stay reviewable

**Status:** Confirmed; implemented in VS-03 by [UI-005](../../implementation/tasks/UI-005.md) (2026-12-07)  
**Date:** 2026-12-07  
**Scope:** What the browser's proposal panel shows when `GET /api/v1/ai` reports `available: false`. Chosen as the recommendation of [UI-005](../../implementation/tasks/UI-005.md) §15 (proposal 4).  
**Refines:** [D111](D111-vs03-ai-unavailable-create-only.md) ("the browser hides the panel when `available` is false"), read as "hides what needs the AI".

## Decision

- **No request box, disclosure, Follow up, or Ask again** while the AI is off.
- **No panel at all** when the project has no stored proposals: the case for every project on a server that never had the AI.
- **With stored proposals,** the panel shows the list and cards with the line "The AI is off on this server. Earlier proposals can still be reviewed, approved, or rejected." Approve, Reject, Undo, and the views work, as D111 provides.
- A failing status route shows "Could not check whether the AI is available." with **Retry**.

## Rationale

- D111 keeps stored proposals readable, rejectable, viewable, and applicable so that a pending review and the history's links survive turning the AI off or an outage; hiding the whole panel would make that unreachable from the browser.

## Alternatives considered

- **Hide the whole panel** whenever the AI is off: simplest, but an open proposal could not be approved or rejected, and the history's links would have no card to open.
- **Always show the panel, disabled:** every user of a server without the AI would see a feature they cannot use.
