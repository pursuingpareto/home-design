# D138 — VS-04 alternatives: saved change sets on a base revision

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** How an alternative to the current design is represented, built, kept, and chosen. Proposal 6 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) (§12), within [D128](D128-vs04-slice-boundary.md) and FR-09. Approved as recommended.  
**Refines:** FR-01's "branches for alternatives" for VS-04: alternatives are change sets, and the history stays linear (D044).

## Decision

- **Record:** an alternative has a label, a base revision, an origin (`user`, or `proposal` with the proposal's ID), and an ordered list of steps under D092's rules: commands of the editing set, at most 20, with D101's step references. It is append-only: each change saves a new **version**, and comparisons name the version they used.
- **Built in the editors:** the user switches the editors to an alternative. Each edit is previewed and validated on that alternative's candidate exactly as if sent alone, then appended. The head does not change.
- **Kept from a proposal:** an open AI proposal can be kept as an alternative with its steps (proposal 8).
- **Chosen by one composite command** (working name `ApplyAlternative {alternative_id, version}`): its steps as one candidate, preview, revision, and operation; consequential; all or nothing; only on its base. It reuses MODEL-007's step execution, and one `UndoToRevision` reverts it (D044).
- **Out of date** when the head moves: it cannot be chosen. **Recreate on the current design** replays its steps on the head as a new alternative, each validated again, for the user to review. Nothing is applied automatically.
- **At most 3 open alternatives per base** (a strawman for the task file to confirm), so a comparison has at most four columns with the current design.
- **The site:** alternatives share the project's one private site ([D131](D131-vs04-private-site.md)); no alternative carries a location.
- **Outside the model:** alternatives, their versions, and their events are project data in a new migration, like proposals; the snapshot schema does not change.

## Rationale

- Nothing changes the current design until the user chooses, as with proposals (principle 5), and an AI proposal is already a change set, so keeping one is natural.
- It reuses the composite command and step checks VS-03 built, and keeps one linear history, undo, and concurrency as they are.
- **The cost:** building by hand needs an "editing an alternative" mode in the browser and a route that appends a validated step; and an alternative of many steps on a large house is slow to build, as D125 found for proposals.

## Alternatives considered

- **Bookmarked revisions:** an alternative is a label on a committed revision, and choosing it is `UndoToRevision`. Nothing new to build, but every alternative must be committed to exist, explorations interleave in the history, and nothing can be compared before it changes the head.
- **Branches** (FR-01): a revision tree with a head per branch. The most general, but it changes concurrency (D026), the history, undo (D044), and every route that assumes one head. The largest option, left for later.

## What this does not decide

What a comparison shows (proposal 7), the AI's part (proposal 8), routes, record fields, and the browser's alternative mode (`ALT-001`, `UI-007`).
