# D128 — VS-04 slice boundary: bounded checks, estimates, and side-by-side alternatives

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** What VS-04 delivers, and what waits for a later slice. Chosen as Option 1 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) §4 (proposal 1), within D006 (automated engineering with professional verification), D014 (cost-aware optimization and alternatives), D015 (environmental impact first-class), and D016 (side-by-side alternatives first).

## Decision

VS-04 delivers the whole roadmap line, "Bounded engineering checks, cost and environmental estimates, alternatives", on the model VS-03 left:

- **A. Bounded engineering checks:** an analysis artifact with checks of supported configurations and an explicit `unsupported` for everything else (FR-07). How far the checks go while open question 5 is unresolved is proposal 2.
- **B. Cost by category:** FR-08's categories beside materials, with ranges (proposal 4).
- **C. Embodied carbon:** material quantities times user-supplied factors, with a declared lifecycle boundary and biogenic carbon reported separately (proposal 5).
- **D. Alternatives side by side:** named alternatives to the current design, compared on cost, carbon, checks, and quantities, and one chosen as a revision (FR-09, D016; proposals 6 and 7).
- **E. Goals:** structured targets that the comparison reads (workflows.md step 2; proposal 9), as [D091](D091-vs03-slice-boundary.md) intended.
- **F, limited:** an AI proposal can be kept as an alternative (proposal 8). The AI does not produce several alternatives at once.

**Not in VS-04:**

- **Generative alternatives in full** (FR-09's "lowest cost, lowest carbon, balanced" from one request): the AI cannot see prices (D096), and "balanced" has no definition yet.
- **Operational energy, lifecycle cost, waste, and durability** (FR-08): they need the whole envelope and climate data (open question 6).

**Unchanged:** open questions 5 and 6 stay open, and no load, design value, price, or factor is derived from a code or a bundled dataset, or invented. Every output stays preliminary (AC-08); automated checks are not professional verification (D006), which VS-06 owns.

## Rationale

- It delivers the whole roadmap line, and the comparison is what makes the estimates useful: "straw bale or stud infill?" and "pegged joints or steel plates?" (D007, D008, D014) get computed answers.
- Goals arrive with their first reader.
- Deriving all five artifacts for an uncommitted candidate is cheap (24–31 ms on Reference House 001 v3, vs-04.md §1), so side-by-side comparison needs no new derivation machinery.
- **The cost:** the largest slice yet (about seven tasks), and its engineering part waits on proposal 2.

## Alternatives considered

- **Option 2, estimates and alternatives now, engineering in VS-04b:** VS-04 would not wait on the engineering question, but FR-07 would get nothing in VS-04.
- **Option 3, engineering first, alternatives in VS-04b:** puts D006 first, but cost and carbon would have nothing to compare against, and the deepest engineering options need inputs that open question 5 leaves open.
- **Option 4, Option 1 plus full generative alternatives:** closest to FR-09's wording, but the AI would aim without prices and "balanced" is undefined.

## What this does not decide

How bounded the engineering checks are, what results say, cost categories and ranges, embodied carbon, what an alternative is, the comparison, the AI's part, goals, and the inputs for the reference house and tests. These are proposals 2–10 of the VS-04 scope proposal; the routine items 11–18 follow from earlier decisions.
