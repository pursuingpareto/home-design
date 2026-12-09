# D136 — VS-04 cost by category, with ranges

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** How VS-04's estimate meets FR-08's categories (materials, labor, subcontractors, site work, permits, contingency) and its ranges. Proposal 4 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) (§10), revised for [D135](D135-vs04-system-supplied-prices-and-factors.md) and approved as recommended.  
**Amends:** artifacts.md §8 when implemented (a new estimate generator version and price table rows; EST-001 §5's owner price book becomes the project's overrides).

## Decision

- **Materials and labor per line:** the price table (D135) gives each estimate line a material range and a labor range, on today's keys (`timber.`, `connection.`, `assembly.`, `wallframing.`), or marks labor as included in the material price. An owner override replaces either.
- **Allowances for subcontractors, site work, and permits:** not derived from the model. The table supplies a range only where a source supports one; otherwise the category is "Missing information". The owner can enter an amount, or mark the category **excluded** with a reason (for example "owner-builder").
- **Contingency:** a default percentage range from the table, with its source, that the owner can override.
- **Ranges:** every amount is low and high; totals sum the lows and the highs separately. A point price is a range of zero width.
- **Gating:** a total range appears only when every line and every category is priced or excluded; otherwise the estimate is **partial**, with what is missing named, and a partial subtotal is never shown as the cost (extends artifacts.md §8.1). Unknown is never 0.
- **Two views,** as [D134](D134-vs04-result-wording-and-detail-levels.md): the simple view shows the total range (or "partial") and a range per category; the detailed view shows each line with its quantity, price range, source, and date, marked "your price" where overridden.
- **Scope said plainly:** the estimate is labeled "Frame and walls only: not the cost of a whole house" and lists what it does not include (foundation, roofing, floors, windows and doors, plumbing, electrical, heating, finishes). Openings stay unpriced (D070).

## Rationale

- Labor is usually the larger part of a timber frame's cost, and per-connection labor is where traditional joinery and engineered connectors differ (D007, D054), so alternatives can be compared on it.
- Allowances that the model cannot derive are honest only where a source supports them; elsewhere the owner knows best, or the category is named as missing.
- The scope label keeps a homeowner from comparing the frame and walls with a whole-house budget.

## Alternatives considered

- **A whole-house allowance per square foot** for everything not modeled: a rough total for a homeowner, but the model's real quantities would be lost inside one large guess. Not adopted.
- **Ranges and contingency only, no labor:** smaller, but it leaves out the larger part of the cost.
- **Labor as one lump sum:** simple, but it cannot change between alternatives.

## What this does not decide

Field names, payload shapes, and the table's file format (`EST-002`); the values (the product owner, D135).
