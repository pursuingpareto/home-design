# D115 — VS-03 browser: the "Ask the AI" panel in the side column

**Status:** Confirmed; implemented in VS-03 by [UI-005](../../implementation/tasks/UI-005.md) (2026-12-07)  
**Date:** 2026-12-07  
**Scope:** Where the browser's proposal panel lives. Chosen as the recommendation of [UI-005](../../implementation/tasks/UI-005.md) §15 (proposal 1), within vs-03.md routine item 14 ("layout, labels, and wording are set in the UI task file").

## Decision

- **An "Ask the AI" panel at the top of the workspace's side column,** above the applied notice and the editors, **on the head route only**, as the editors are (a historical revision is read-only).
- In order: the request box with the disclosure line ([D096](D096-vs03-what-the-ai-sees.md)), then the project's proposals newest first (the first page of 50, with **Show earlier**), then the open card.
- **One card open at a time.** Choosing a list entry opens its card; a new answer opens its own card.

## Rationale

- The panel sits beside what it changes (the editors and the history) and leaves the views full size, which the before-and-after review needs ([D117](D117-vs03-browser-before-after-views.md)).
- The cost is a taller side column: the editors move down by the panel's height.

## Alternatives considered

- **A ninth editor tab, "AI":** tabs show one at a time, so a pending proposal would be hidden whenever another tab is chosen.
- **A full-width panel above the views:** more room for long cards, but it pushes the views below the fold.
- **A page of its own:** the most room, but the views and history would be a navigation away from the card.

## What this does not decide

The card's parts and wording, the request box, and the list's details (UI-005 §5–§6, routine).
