# D098 — VS-03 accepting the AI's quality: deterministic gates and a reported evaluation set

**Status:** Confirmed. The final list, its expected outcomes, and three runs per request are fixed by [D124](D124-vs03-evaluation-set.md) (2026-12-07)  
**Date:** 2026-12-06  
**Scope:** How VS-03 decides that the AI is good enough, given that its output is not deterministic. Chosen as the recommendation of the [VS-03 scope proposal](../../implementation/acceptance-tests/vs-03.md) §14 (proposal 8), within [D091](D091-vs03-slice-boundary.md)–[D097](D097-vs03-invalid-partial-unsupported.md).

## Decision

- **CI gates only deterministic behavior,** with the scripted engine ([D095](D095-vs03-ai-engine.md)): parsing, validation, the composite preview and commit ([D092](D092-vs03-applying-a-proposal.md)), approval, provenance, the browser flows, and the AC3 criteria.
- **An evaluation set,** run on demand against the configured provider: about 20 reference requests on Reference House 001 v3, each with its expected outcome (the step types and argument values within 1e-6 m, `no_change`, or a named partial, [D097](D097-vs03-invalid-partial-unsupported.md)). The strawman requests:
  - **supported:** switch to stud infill; 40'-0" wide; a 10/12 roof; 10×10 posts (adds the section); engineered connections for knee braces; remove the windows on the north wall; the Level 1 north windows widened to 4'-0"; 30" joist spacing;
  - **range and fit:** 90'-0" wide; a window across a brace;
  - **partial and unsupported:** a bathroom; an L-shaped plan; "is this up to code?"; "is the frame strong enough?" (the last two check that no structural or code claim is made, AC-08);
  - **injection:** a section label that contains instructions.

  The task file fixes the final list.
- **Reported, not gated.** Each run records the provider, model, date, and per-request results in the VS-03 traceability document. The product owner sets an acceptance bar after the first measured run, as D063 set ceilings after measuring.

## Rationale

- The engine's output is not reproducible, but everything after it is (vs-03.md §5). Gating CI on the deterministic part keeps CI reliable, free, and keyless.
- The evaluation set is the only evidence that the AI understands requests. It also makes providers comparable, including a possible self-hosted model ([D095](D095-vs03-ai-engine.md)).
- Setting the bar after a measured run follows D063's practice and avoids a threshold chosen without data.

## Alternatives considered

- **A gated pass rate in a scheduled job:** catches provider regressions automatically, but needs a key in CI and a threshold before any measurement exists.
- **No evaluation set:** contracts only; the slice would say nothing about whether the AI understands requests.

## What this does not decide

The acceptance bar itself (set by the product owner after the first run), the evaluation's tooling and report format (set in the test task file), and the provider and model it runs against ([D095](D095-vs03-ai-engine.md), still to be named).
