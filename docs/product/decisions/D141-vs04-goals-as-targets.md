# D141 — VS-04 goals: frame-and-walls targets, compared and never enforced

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Which goals VS-04 records, where, and how comparisons use them (workflows.md step 2). Proposal 9 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) (§15), revised for [D136](D136-vs04-cost-by-category.md) and [D137](D137-vs04-embodied-carbon.md) (estimates cover the frame and walls only) and approved as recommended. The goals [D091](D091-vs03-slice-boundary.md) left to VS-04.

## Decision

- **Up to three optional numeric targets per project:**
  - a **budget for the frame and walls** (with currency), compared with the cost range of D136;
  - an **embodied carbon ceiling for the frame and walls** (A1–A3, D137);
  - a **wall heat-loss target** (area-weighted U-value, D071).
- **Stored per project outside the model,** versioned: changing a target creates no revision.
- **Compared, not enforced:** each comparison column (D139) says, per target, "within target", "over target", "range straddles target", or "missing information". The word is always "target", never "requirement met" or "compliant".
- **Not read by the AI** ([D140](D140-vs04-ai-and-ready-made-alternatives.md)).
- **Not in VS-04:** whole-house budgets (they wait for an estimate that covers the whole house), goals captured from natural language (workflows.md step 1), and space or program goals (rooms are not modeled).

## Rationale

- Targets must match what is computed: comparing a whole-house budget with a frame-and-walls estimate would mislead a homeowner. Timber framers commonly quote the frame package on its own, so a frame-and-walls budget is one a homeowner can set.
- Outside the model, targets stay a matter of the project, not of the design's history, like the tables' overrides and the site.

## Alternatives considered

- **A whole-house budget recorded now but not compared:** captures workflows.md step 2, but the comparison's main row would read "can't compare yet".
- **Goals as model records:** versioned with the design, but a schema bump for records only the comparison reads.
- **No goals in VS-04:** D091 already deferred them once, to this slice.
