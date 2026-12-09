# D144 — VS-04 reading the ASCE snow reply: only a positive number is a load

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** How the ASCE Hazard Tool adapter turns a snow reply into a result. Proposal 2 of [SITE-001](../../implementation/tasks/SITE-001.md) (§3, §7.2, §7.3, §16), within [D132](D132-vs04-site-loads-and-design-value-sources.md). Approved as recommended.  
**Refines:** D132's case-study rule, for what ASCE's documentation leaves open.

## Context

ASCE's API documentation (the "Hazard Tool API Documentation" PDF, dated 2025-02-04) gives 7-22's ground snow load as `riskCategoryXX` for the risk category requested. It documents "Case Study" only for ASCE 7-10 and 7-16, and for 7-22 in Alaska, where a case-study load "will be given as '0' (which should be understood as 'N/A')". How 7-22 reports a case-study site in the contiguous United States is not documented.

## Decision

- **`found`** only when `riskCategory2` (Risk Category II, a single-family house) is a finite number greater than 0, as text or a number.
- **`unsupported` / `case_study`** when "Case Study" (in any letter case) is any snow value or note. The checks say "Not checked": this site needs a site-specific snow study (D132).
- **Alaska sites are `unsupported` / `alaska_local_values`:** ASCE's notes there require local adjustments (in some places an increase of 15% per 100 ft above the cited elevation) that the product does not apply.
- **`not_available` / `no_value`** for 0, a missing, empty, or negative value, or `noSnowFeatures` true: a 0 may mean "N/A", and unknown is never 0 ([D075](D075-vs02b-declared-property-values.md)). A site where it does not snow reads "Missing information" for snow, never a 0 the product cannot vouch for.
- **`not_available` / `unrecognized_reply`** for any other shape.

## Rationale

- Treating an undocumented "0" as zero snow would check a case-study site as snowless, the unconservative error; treating it as missing is conservative and honest.
- Vermont, the first target, is unaffected by the Alaska rule, which would need a method of its own.

## Alternatives considered

- **Take 0 as 0 outside Alaska:** snowless sites are checked with no snow, but a contiguous-US case-study site reported as "0" would be checked as snowless.
- **Support Alaska** with `Value2` and the 15%-per-100-ft rule: more coverage, but it needs a cited elevation per town.
- **Wait for ASCE to document 7-22 case studies** before building the adapter: certain, but the adapter would wait for the license.

## Follow-up

With the license, the product owner asks ASCE how a 7-22 case-study site in the contiguous United States is reported (SITE-001 §15); live recordings then replace the documentation-based fixtures.
