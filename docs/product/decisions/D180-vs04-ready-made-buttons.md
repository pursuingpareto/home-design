# D180 — VS-04 ready-made alternatives in the browser

**Status:** Confirmed  
**Date:** 2026-12-15  
**Implemented:** [UI-007](../../implementation/tasks/UI-007.md) (2026-12-15).  
**Scope:** Where the ready-made alternatives appear in the browser and how they are labeled. Proposal 4 of [UI-007](../../implementation/tasks/UI-007.md) (§5.3, §18), approved as recommended.  
**Refines:** [D140](D140-vs04-ai-and-ready-made-alternatives.md) (one-click ready-made alternatives; where they appear and their labels left to the browser task) and [D177](D177-vs04-comparison-page.md) (the Alternatives panel).

## Decision

- **Buttons in the Alternatives panel,** under **Ready-made alternatives**, one per offer, in the order served, labeled with the server's label ("Stud infill walls", "All engineered connections").
- **One line under each button** says what it changes, made from the offer's steps: "Every wall uses <assembly> (1 change)." or "Every joint type that is not <engineered | traditional> becomes its <engineered | traditional> choice (n changes).", with **Show the changes** listing them.
- **One click creates it,** named with the server's label. Nothing is chosen.
- **No offers:** "No ready-made alternatives change this design."
- **Words describe the change, never its effect:** no "cheaper", "greener", or "stronger".

## Rationale

- One click, as D140 asks, in the panel where the owner already makes alternatives. The server's label reads well as the alternative's name in the list and the comparison.

## Alternatives considered

- **Labels as questions:** friendlier, but odd as a name in the list and the comparison.
- **A naming dialog first:** one more click, against "one-click"; an alternative cannot be renamed later (records are append-only).
- **The buttons in the comparison as empty columns:** beside the figures, but unseen until the comparison is opened.
