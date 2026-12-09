# D153 — VS-04 the checks record the date a snow load was found

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Whether the structural checks show when the site's snow load was looked up, and how that date enters their fingerprint. Proposal 7 of [ANL-001](../../implementation/tasks/ANL-001.md) (§19), reconciling [D134](D134-vs04-result-wording-and-detail-levels.md)'s detailed view ("the lookup's date") with [SITE-001](../../implementation/tasks/SITE-001.md) §8.2's fragment, which leaves `retrieved_at` out of fingerprints, and with [D061](D061-vs02-selector-contents.md)'s exactness. Approved as recommended.  
**Refines:** SITE-001's fingerprint fragment, for the `structural_checks` artifact only.

## Decision

- **`structural_checks` records `retrieved_on`,** the UTC day (`YYYY-MM-DD`) of the snow result's `retrieved_at`, **only when the snow result is `found`**, in its basis beside the ground snow load.
- **Its fingerprint holds that date** with SITE-001's fragment, so the payload never shows a date its fingerprint does not cover.
- **`not_available` and `unsupported` results show no date and add none**; the elevation's date is not recorded.
- SITE-001's `SiteInputs.fingerprint_fragment()` itself is unchanged; the checks add the date to their own external inputs.

## Rationale

- D134's detailed view asks for the lookup's date, so an engineer can see how current the snow load is.
- A found load is never looked up again for the same point ([D143](D143-vs04-site-lookup-failures-and-repeats.md)), so the date changes only when the point does, and repeated sets of a missing load add no staleness.
- A day is enough for traceability and less identifying than a timestamp.

## Alternatives considered

- **No date in the artifact,** the browser showing the site's current date: the fragment stays as built, but a printed detailed view mixes the artifact with live data, and a historical revision would show today's lookup date.
- **The full timestamp:** more precise, the same staleness, and more identifying than needed.
