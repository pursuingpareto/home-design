# D170 — VS-04 an alternative's last step can be removed

**Status:** Confirmed  
**Date:** 2026-12-14  
**Scope:** How an alternative can be changed after a step is appended. Proposal 2 of [ALT-001](../../implementation/tasks/ALT-001.md) (§17), approved as recommended.  
**Refines:** [D138](D138-vs04-alternatives-as-change-sets.md) ("each edit is … appended").

## Decision

- **Steps are appended, and the last step can be removed** ("undo last change" inside the alternative). Removing saves a new version holding the steps without the last; every earlier version is kept.
- **Nothing is validated again on removal:** the remaining steps were already accepted as a prefix.
- An alternative cannot remove a step other than the last; to change an earlier step, the user removes back to it, or discards and rebuilds.

## Rationale

- A layperson who makes a wrong edit can step back without discarding the whole alternative, and the alternative never holds two steps that cancel.
- Removing only the last step never makes another step fail, so the user never meets errors about steps they did not touch.

## Alternatives considered

- **Append only:** D138's words exactly; a mistake means discarding and rebuilding, or appending a reversing step.
- **Remove any step,** validating the later steps again: the most flexible, but removing an early step can make later ones fail (a `SetOpening` after its `AddOpening` is removed).
