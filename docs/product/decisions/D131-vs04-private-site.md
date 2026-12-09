# D131 — VS-04 the site: private project data, apart from the design

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** How a project's site location is given, stored, and kept private. Sub-question 3 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) §8.6, within [D129](D129-vs04-system-estimated-loads-and-member-strength.md) and [D130](D130-vs04-design-standards.md). Approved as revised for the product owner's requirement below.

## Product owner requirement

Users will eventually be able to **share their designs with each other without revealing the location of their homes**. The first recommendation, a `Site` record in the model set by a `SetSite` command, was revised because a location in the model would travel with every snapshot, revision, and shared copy.

## Decision

- **Coordinates only:** a project's site is its latitude and longitude. The address is not stored.
- **Set by a map pick:** a layperson picks the house's spot on a map, with a place or address search to get there. The map tiles and the search are external services, named in the UI task file with a disclosure like the AI panel's (D096).
- **Private project data, outside the model:** the site is stored per project, owner-only (D050), outside the snapshot, as the price book is. It is never in a snapshot, revision, operation, artifact payload, log line, or the AI's context. The snapshot schema stays at version 3, and there is no site command. Setting the site creates no revision; it makes stale only the artifacts that read it, as a price book does (item 15).
- **Replaceable and deletable, not append-only:** the location is personal data, so the owner can change or remove it.
- **Traceable by derived values:** each analysis records the site values it used (for example the ground snow load and the elevation), not the coordinates, so a result stays traceable after the location is changed or deleted (principle 6). The fingerprint holds the derived values.
- **Elevation** comes from the data source at the coordinates and is shown to the user, not entered (sub-question 4).
- **The AI** receives neither the coordinates nor the derived site values, only whether a site is set (refines D096).
- **Alternatives** of a project share its one site (proposal 6).

## Constraint for the sharing work (VS-06)

A shared design carries no location; the recipient's own site supplies the loads. The derived values (a ground snow load with an elevation) still narrow the region, not the house. Whether a shared copy carries analysis results with those values, or only the design, is for the sharing work to decide.

## Rationale

- Keeping the location out of the design means no sharing path has to remember to remove it, and no revision history keeps past locations.
- A design checked for one snow region can be placed on another site and checked again.
- Recording the values an analysis used, rather than the location, keeps traceability without keeping personal data.

## Alternatives considered

- **A `Site` record in the model** (the first recommendation): revisioned and undoable with the design, but it travels with every snapshot and shared copy, and the schema moves to version 4.
- **Typed coordinates only,** with no map or search: no external services, but error-prone for a layperson.
- **A town from a list:** simple, but snow loads vary with elevation within a town, so a town value either overstates or understates.

## What this does not decide

The source and licensing of site loads, elevation, and timber design values, and which load types are in scope (sub-questions 4–5 of vs-04.md §8.6). The map and search providers (the UI task file).
