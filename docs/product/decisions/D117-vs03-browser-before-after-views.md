# D117 — VS-03 browser: before and after in the existing views

**Status:** Confirmed; implemented in VS-03 by [UI-005](../../implementation/tasks/UI-005.md) (2026-12-07)  
**Date:** 2026-12-07  
**Scope:** How the browser shows a proposal's `plan2d` and `mesh3d` ([D094](D094-vs03-inspecting-a-proposal.md)). Chosen as the recommendation of [UI-005](../../implementation/tasks/UI-005.md) §15 (proposal 3).

## Decision

- **While an open proposal is under review,** the existing views panel shows the proposal's result ("After"), loaded from the candidate views route with the preview's `command_id` as soon as the preview succeeds.
- **A banner** says "Showing the proposal's result. Nothing is saved until you approve." with a **Before / After** switch; "Before" is the proposal's base revision's stored views. Plane tabs, the view switches, and the camera are kept across the switch.
- **Picking is off** in the candidate views, and the selection is cleared on entering; the rest of the page (schedules, estimate, editors) stays on the head.
- **Closing, approving, or rejecting** the card returns the views to the head.
- **Closed proposals** (applied, rejected, superseded) have **Show result**, which loads their views the same way, with "Before" their base revision's views.

## Rationale

- The views keep their full size, and the same place is compared by switching, not by reading two small views.
- One 3D scene at a time keeps the cost of the largest candidates (258 framing boxes) as today.

## Alternatives considered

- **Side by side:** both at once, but each view at half width and a second WebGL scene.
- **On demand only:** saves 0.2–1.5 s and about 300 kB per review, but D094's views would be a click away rather than part of every review.
- **Small views inside the card:** keeps the main views on the head, but too small at 400 px to check where openings and framing are.

## What this does not decide

The banner's test hooks and the views' error states (UI-005 §8.3, §13, routine).
