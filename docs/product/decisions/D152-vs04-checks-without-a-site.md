# D152 — VS-04 checks the members that do not need the site

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Which members VS-04's checks report when the site's snow load is missing or the site is a case study. Proposal 6 of [ANL-001](../../implementation/tasks/ANL-001.md) (§19), reading AC4-01 ("With no site, no site lookup, or no design values, the checks say 'Missing information' with what is missing") within [D132](D132-vs04-site-loads-and-design-value-sources.md) and [D134](D134-vs04-result-wording-and-detail-levels.md). Approved as recommended.

## Decision

- **Each member is checked when every input its own loads need is available.** A member needs the snow load when any roof load reaches it along the checks' load path (ANL-001 §6, §10.3): purlins, rafters, the eave beams on the eave lines, the tie beams, and every post under them.
- **With no site, or a snow load that is not available,** only those members say "Missing information" ("No site set: the snow load depends on where the house is", or the lookup's reason); the others are checked. On Reference House 001, 50 members need the snow load and 58 (joists, Level 1 beams, the eave beams and posts on the middle grid line) do not.
- **A case-study or Alaska site** makes the same members "Not checked" with D132's reason; the others are checked.
- **Missing design values or densities** work the same way: only the members that need the missing row say so.
- The summary still counts "Missing information" and "Not checked" first, and there is no whole-house verdict (D134).

## Rationale

- A floor member's check does not depend on where the house is, so withholding it adds nothing; a layperson sees floor results before choosing a site.
- AC4-01's "with what is missing" names a member's missing input, which is only meaningful per member.

## Alternatives considered

- **Every member "Missing information" until a site is set** ("Set your site to check the structure"): one simple message, but floor results are withheld for no technical reason.
