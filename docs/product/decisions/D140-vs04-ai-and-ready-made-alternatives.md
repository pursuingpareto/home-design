# D140 — VS-04 the AI's part, and ready-made alternatives

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Whether and how the AI produces alternatives, and what alternatives the system offers without it. Proposal 8 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) (§14), revised for the layperson direction ([D129](D129-vs04-system-estimated-loads-and-member-strength.md)) and approved as recommended.  
**Refines:** [D096](D096-vs03-what-the-ai-sees.md) (what the AI sees) and the engine's instructions (vs-03.md item 12).

## Decision

- **Keep a proposal as an alternative:** an open VS-03 proposal can be kept as an alternative with its steps (origin `proposal`, [D138](D138-vs04-alternatives-as-change-sets.md)) instead of approved; the proposal's record and events say so.
- **Ready-made alternatives, no AI:** the comparison offers one-click alternatives that each switch one catalog choice:
  - the other wall assembly (straw bale or stud infill, D068);
  - all-engineered connections, or all-traditional connections (D054).

  They work with the AI off, are deterministic, and are tested exactly.
- **What the AI sees is unchanged** (D096): no price or carbon table, no overrides, no check results, no goals, and no site values or coordinates ([D131](D131-vs04-private-site.md)). It proposes design changes; the server computes their cost, carbon, and checks.
- **No claims of savings:** the engine is instructed never to say an alternative is cheaper, lower in carbon, stronger, or within loads. The evaluation set (D124) gains requests that invite such claims (for example "make it cheaper", "lower the carbon", "make the beams strong enough").

## Rationale

- A layperson may not know what to ask; the two ready-made alternatives answer the product's signature questions (D007, D008) in one click.
- The AI's suggestions are judged only by the server's figures, so nothing it says about cost, carbon, or strength can be mistaken for a result (principle 7, FR-09).

## Alternatives considered

- **Full generative alternatives** (three per request): set aside in [D128](D128-vs04-slice-boundary.md).
- **Let the AI see the tables and figures:** better aim, but more project data leaves the server, and the AI could restate figures as its own claims.
- **Keep-as-alternative only:** smaller, but with the AI off a layperson builds every alternative by hand.

## What this does not decide

Where the ready-made alternatives appear in the browser, and their labels (`UI-007`); the new evaluation requests' exact wording and expected outcomes (`TEST-005`).
