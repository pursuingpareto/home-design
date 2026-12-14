# D171 — VS-04 recreating an alternative is all or nothing

**Status:** Confirmed  
**Date:** 2026-12-14  
**Scope:** What recreating an out-of-date alternative on the current design does when a step no longer applies. Proposal 3 of [ALT-001](../../implementation/tasks/ALT-001.md) (§17), approved as recommended.  
**Refines:** [D138](D138-vs04-alternatives-as-change-sets.md) ("replays its steps on the head as a new alternative, each validated again, for the user to review").

## Decision

- **Every step must still apply.** Recreating runs the out-of-date alternative's latest steps on the current head; if each is accepted, a new alternative (origin `recreated`) holds exactly those steps, for the user to review and compare. Nothing is applied.
- **If any step is refused, nothing is stored,** and the refusal names the failing step and why, so the user can rebuild from that step by hand. The original stays out of date.

## Rationale

- A recreated alternative is always exactly what the user built, never a silently different set of steps.

## Alternatives considered

- **Keep the steps that still apply,** skipping and listing each that fails: most of the work kept, but the result is not what was built, and a skipped step can make later ones fail (a skipped `AddOpening` makes its `SetOpening` fail).
- **Stop at the first failure and keep the steps before it:** a valid prefix, but still silently different from the original.
