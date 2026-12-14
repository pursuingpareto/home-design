# D169 — VS-04 at most three open alternatives, on the current design

**Status:** Confirmed  
**Date:** 2026-12-14  
**Scope:** How many alternatives a project may have open, and which count and are compared. Proposal 1 of [ALT-001](../../implementation/tasks/ALT-001.md) (§17), approved as recommended.  
**Refines:** [D138](D138-vs04-alternatives-as-change-sets.md) ("at most 3 open alternatives per base", a strawman for the task file to confirm) and [D139](D139-vs04-comparing-alternatives.md) (columns).

## Decision

- **At most 3 open alternatives per project.** An alternative is open when it is neither chosen nor discarded and its base is the current head. Creating, keeping, or recreating a fourth is refused (`ALTERNATIVE_LIMIT`).
- **Out-of-date, chosen, and discarded alternatives do not count.**
- **Only open alternatives are compared:** a comparison has the current design and at most three alternatives. An out-of-date alternative is listed, and can be recreated on the current design or discarded, but is not a comparison column.

## Rationale

- Four columns is what a screen can show side by side.
- An alternative built on an older design, compared with today's, would mix two designs' figures, and its figures would not be those of any revision choosing could make now (D139's invariant).

## Alternatives considered

- **A higher limit** (5 or 10), with the comparison choosing up to three to show: more room to explore, but a list to manage and a second choice to make.
- **Out-of-date alternatives compared too,** labeled "built on an earlier design": old work visible without recreating it, but its figures match no revision that could be made now.
