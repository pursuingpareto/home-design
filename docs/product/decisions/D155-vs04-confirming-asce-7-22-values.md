# D155 — VS-04 ASCE 7-22's values: merge on cited secondary sources, confirm before real design values

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** When the ASCE 7-22 values that VS-04's checks use are confirmed against the standard's text, which was not available while drafting. Proposal 9 of [ANL-001](../../implementation/tasks/ANL-001.md) (§19; the values and their sources in §3.1). Approved as recommended.

## Decision

- **`ANL-001` is implemented and merged on the cited values** of its §3.1: Table 4.3-1's live loads; §2.4.1's ASD combinations with 0.7S ([D147](D147-vs04-allowable-stress-design.md)); Tables 7.3-1 to 7.3-3 and Figure 7.4-1 ([D148](D148-vs04-conservative-snow-factors.md)); §7.3.3's minimum load and its slope limit; §7.6.1's slope range and drift equation ([D151](D151-vs04-unbalanced-snow-w2.md)); and IBC 2024 Table 1604.3's limits ([D150](D150-vs04-deflection-limits.md)). Each is cited to the secondary source it came from.
- **The product owner, or an engineer with the standards, confirms each value against ASCE 7-22 (and IBC 2024) before the real NDS design-value table gets rows,** and the confirmation is recorded in the decision that adds those rows.
- **A value that differs** is corrected as a new method version, with the hand calculations redone; until the NDS rows exist, only test results change.
- The detailed view's basis names the method version, so a result shows which values it used.

## Rationale

- No real result can appear before the NDS design values arrive (every checked member needs them; [D154](D154-vs04-dead-loads-from-public-sources.md) adds only densities), so confirming then costs nothing in what users see.
- VS-04 does not wait on buying the standard.

## Alternatives considered

- **Confirm before implementing:** certain, but VS-04 waits on a purchase.
- **Confirm before merging ANL-001:** the same wait, later.
