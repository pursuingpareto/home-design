# D179 — VS-04 when the browser reads the comparison

**Status:** Confirmed  
**Date:** 2026-12-15  
**Implemented:** [UI-007](../../implementation/tasks/UI-007.md) (2026-12-15).  
**Scope:** When the comparison page asks the server for the comparison. Proposal 3 of [UI-007](../../implementation/tasks/UI-007.md) (§7.6, §18), approved as recommended.  
**Refines:** [D139](D139-vs04-comparing-alternatives.md) (the comparison is derived on request and never stored) and [D177](D177-vs04-comparison-page.md) (the comparison on a page of its own).

## Decision

- **Opening the comparison page reads it:** Compare, Back to comparison, a reload, or a link. While it loads the page shows "Comparing… n s", and Back to the design stays available.
- **On the page, it is re-read after a change made there** (a target saved, a choice that changed nothing, a refusal that re-reads) and on **Compare again**. The previous table stays, dimmed, with "Updating…", until the new one arrives. Requests are not stacked.
- **The header says when the figures were read** ("Figures read at 14:32, revision n"). A change made in another tab is seen only when the page is opened again or Compare again is pressed.
- **Nothing is read for the comparison in the workspace,** and nothing about it is kept in browser storage.
- **A failure** shows the error with **Try again**; the old table is never shown as current.

## Rationale

- Each read costs seconds of server time (about 5.6 s for three 20-change alternatives on the reference house, ALT-001 §20), so it is spent only when the owner is looking at the comparison.
- Reading afresh on every opening, with the time shown, keeps a stale table from sitting beside a changed design.

## Alternatives considered

- **Also re-read when the tab regains focus:** catches other tabs' changes, at seconds of server time on every return.
- **Keep the last comparison for the session and show it first,** marked with its time: faster to return to, but invites choosing from stale figures.
