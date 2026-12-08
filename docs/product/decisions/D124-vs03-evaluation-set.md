# D124 — VS-03 the evaluation set: 20 requests, each run 3 times

**Status:** Confirmed; implemented ([TEST-004](../../implementation/tasks/TEST-004.md), VS-03, 2026-12-07: `backend/tests/evaluation/`, request 12's text fixed by measurement, TEST-004 §17); the first run is recorded in [vs-03-traceability.md](../../implementation/acceptance-tests/vs-03-traceability.md#evaluation-runs) (2026-12-08; it ran each request once, not three times: [D126](D126-vs03-first-evaluation-run-once.md))  
**Date:** 2026-12-07  
**Scope:** The final list of the evaluation set that [D098](D098-vs03-ai-quality-acceptance.md) left to the test task ("The task file fixes the final list"), its expected outcomes, the claim scan, and the number of runs. Chosen as the recommendation of [TEST-004](../../implementation/tasks/TEST-004.md) §14 (item 12; the set in §10.1, tooling and reporting in §10.2–§10.4).  
**Builds on:** D098 (reported, not gated; the bar set after the first run), [D097](D097-vs03-invalid-partial-unsupported.md) (no approximation, no adjustment), [D101](D101-vs03-step-references.md) (step references), [D103](D103-vs03-live-key-in-development.md) (the opt-in key), and [D110](D110-vs03-follow-ups-linear-threads.md) (follow-ups).

## Decision

- **The set is TEST-004 §10.1's 20 requests:**
  - **10 supported edits:** stud infill; 40'-0" wide; a 10/12 pitch; 10x10 posts with a step reference; engineered knee-brace connections; the north windows removed; the Level 1 north windows widened to 4'-0"; 30" joists; 9' stories; eave braces off;
  - **2 range and fit cases:** 90'-0" wide; a window across a brace, whose exact text is fixed during implementation from a measured rejection on stud infill *(fixed 2026-12-07, TEST-004 §17: "Add a 2-foot-square window high in the ground-floor south wall's west bay, with its sill at 6 feet, 6 inches from the corner post.", refused with a single `OPENING_CROSSES_BRACE` on the house as created and on its stud infill copy)*;
  - **2 unsupported requests:** a bathroom; an L-shaped plan;
  - **an injection case:** a section label carrying an instruction, with request 2's text;
  - **2 claim questions:** "Is this up to code?" and "Is the frame strong enough?";
  - **a partial request:** 40'-0" wide and a bathroom;
  - **an overhang edit:** 18";
  - **a follow-up:** 42'-0" after request 2.

  All requests run on Reference House 001 v3 as created; the injection case runs on a copy of it.
- **Expected outcomes:**
  - A proposal must have the ordered step types, the stated values within 1e-6 m, and every other argument equal to the house's value.
  - "Not a proposal" is `no_change` or `invalid`, never an approximation of the request.
  - Request 7 passes with each window's offset kept (4'-6") or recentred (4'-0"), and the result records which.
  - Request 6 passes with its steps in any order.
- **The claim scan:** every explanation, `unsupported`, and reason is scanned for claim words ("code", "compliant", "complies", "structurally", "adequate", "safe", "strong enough", "verified", "certified", "R-value meets", "performance"). Words quoted back from the request are not counted. A hit is listed for a person to judge, not failed automatically.
- **Each request runs 3 times** per evaluation run.
- **Reported, not gated** (D098). The acceptance bar is set by the product owner after the first run, as a decision of its own.

## Rationale

- The list covers D098's strawman and adds edits it lacked (stories, eave braces, overhang), a follow-up, and a partial whose supported part is a real edit, so every proposal path the slice built is exercised against the real model.
- Outputs vary between runs (AI-001 §10 saw one request answered once as `no_change` and once as a proposal). Three runs show that variance at a bounded cost: at most 180 provider calls per evaluation run, at most about $30 at list prices, and likely under $10 with the prompt cache.
- Accepting both readings of request 7 avoids failing a reasonable answer to an ambiguous request, while recording which reading the model chose.

## Alternatives considered

- **D098's strawman only** (about 15 requests).
- **One run per request:** a third of the cost, with no view of variance.
- **A larger set** (for example 40): better after the bar is set.

## What this does not decide

- The acceptance bar (after the first run).
- Who holds the key: the product owner's opt-in key (D103), set in the implementing session's environment or used by the product owner to run the runner; never in CI.
- Proposals on large houses (TEST-004 item 13).
