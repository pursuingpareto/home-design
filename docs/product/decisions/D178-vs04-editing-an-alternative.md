# D178 — VS-04 editing an alternative in the browser

**Status:** Confirmed  
**Date:** 2026-12-15  
**Implemented:** [UI-007](../../implementation/tasks/UI-007.md) (2026-12-15).  
**Scope:** How the browser builds an alternative in the editors. Proposal 2 of [UI-007](../../implementation/tasks/UI-007.md) (§6, §18), approved as recommended.  
**Refines:** [D138](D138-vs04-alternatives-as-change-sets.md) (the editors build alternatives; each step validated as if sent alone; the head unchanged), [D117](D117-vs03-browser-before-after-views.md) (the Before / After switch), and [D170](D170-vs04-remove-last-step.md) (remove the last change).

## Decision

- **The whole workspace opens on the alternative** at `#/projects/<id>/alternatives/<aid>` (its latest version), reached by **Edit** and **Open it**, and kept across a reload.
- **A banner** says "Editing alternative '<label>' (n of 20 changes). The current design does not change until you choose this alternative.", with **Back to the current design**, **Undo last change**, **Choose this alternative**, and the numbered list of changes.
- **Everything on the page follows the alternative:** the editors, the 2D and 3D views (with Before / After, Before being the base revision), the schedules, the members table, and the Structure, Cost, and Carbon summaries, each headed with the alternative's name.
- **Picking stays on** in the views, with joins from the candidate's own schedules (D086), so the Walls tab can edit openings.
- **Routine changes are appended at once;** consequential ones are previewed on the candidate and shown in the editors' impact dialog, whose button reads **Add to alternative**.
- **Not on this route:** the AI panel, the history, Your prices and Your carbon factors, and the revision bar. The Site panel is read-only.

## Rationale

- The owner sees the cost and carbon of each change as they make it, in about 30 ms per artifact, without waiting seconds for the comparison.
- One design on the page at a time; the existing editors and command flow are reused, as D138 asks.

## Alternatives considered

- **A mode in the current design's workspace,** where only the editors and views follow the alternative (as D117): no new route, but the summaries show another design, and the figures come only from the comparison.
- **A step-list form without the editors:** small, but repeats the editors' fields, against D138.
