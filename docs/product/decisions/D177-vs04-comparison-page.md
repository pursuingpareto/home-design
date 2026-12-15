# D177 — VS-04 where alternatives and the comparison live in the browser

**Status:** Confirmed  
**Date:** 2026-12-15  
**Implemented:** [UI-007](../../implementation/tasks/UI-007.md) (2026-12-15).  
**Scope:** The browser layout for alternatives, the comparison, and targets. Proposal 1 of [UI-007](../../implementation/tasks/UI-007.md) (§4, §18), decided by the product owner for the alternative "a comparison page at its own route" instead of the recommendation (the comparison full width below the views).  
**Refines:** [D139](D139-vs04-comparing-alternatives.md) (the comparison, its detailed view, any column in 2D and 3D) and [D174](D174-vs04-browser-layout-for-results.md) (short summaries in the side column, wide content given its own room).

## Decision

- **An Alternatives panel in the side column,** after the Carbon summary and before the history: the list, New alternative, the ready-made buttons, **Compare**, and **Your targets**. Earlier alternatives sit under a closed **Earlier alternatives**.
- **The comparison is a page of its own** at `#/projects/<id>/compare`, on the current design only. **Compare** opens it in the same tab. It takes the full window, without the editors around it, with **Back to the design**. It has print styles: the buttons are hidden and the header names the project, the revision, and when the figures were read. Below 760 px wide the table scrolls sideways with the row names fixed.
- **Show in views** on a column returns to the workspace with that column's candidate in the 2D and 3D views, under D117's banner and Before / After switch. The banner adds **Back to comparison**. Which candidate is shown is held in the page, not the URL; a reload shows the current design.
- **Edit** on a column opens the alternative for editing. **Choose** runs on the comparison page and, after the commit, returns to the workspace.
- **Your targets** opens below the Alternatives panel, one editor at a time. The comparison page's Targets row opens the same editor on that page.

## Rationale

- The comparison gets the most room and prints cleanly, as the Details pages do (D174). Side by side is the point of D139.
- The cost is that the figures and the views are not on one screen: Show in views leaves the page, and Back to comparison returns to it.

## Alternatives considered

- **The comparison full width below the views** (the recommendation): the views and the figures on one screen, but less room and no clean print.
- **The comparison in the side column, one column at a time:** loses side by side.
- **A comparison dialog:** hides the views Show in views would use.
