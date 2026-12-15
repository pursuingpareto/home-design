# D174 — VS-04 where the site and results live in the browser

**Status:** Confirmed  
**Date:** 2026-12-14  
**Implemented:** [UI-006](../../implementation/tasks/UI-006.md) (2026-12-14).  
**Scope:** The browser layout for the site, structural checks, cost, and carbon. Proposal 2 of [UI-006](../../implementation/tasks/UI-006.md) (§4, §17), approved as recommended.  
**Refines:** [D134](D134-vs04-result-wording-and-detail-levels.md) (a simple view and a printable detailed view), [D136](D136-vs04-cost-by-category.md), and [D137](D137-vs04-embodied-carbon.md) (two views each).

## Decision

- **Short summaries in the side column:** site, structure, cost, and carbon panels, each with its words or totals, its status, and a **Details** link.
- **The members table runs full width below the 2D and 3D views:** one row per member (about 108 on the reference house), which does not fit the 400 px column.
- **The map opens in a dialog** (720 × 560 px, full screen on narrow windows), on the disclosure first, so no tile is requested until the owner asks.
- **The detailed views are printable pages at their own routes** (`#/projects/<id>/details/checks|cost|carbon`), opened in new tabs, with print styles and without the editor around them.

## Rationale

- The simple view stays beside the design where the owner works; the wide table and the engineer's detail get the room they need, and a page of its own prints cleanly, as D134 asks.

## Alternatives considered

- **Tabs in the side column:** tidier, but the members table is cramped at 400 px.
- **Full-width panels with Simple and Detailed tabs:** push the views down the page.
- **Details expanded in place:** no new routes, but printing them is awkward.
