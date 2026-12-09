# D130 — VS-04 design standards: ASCE 7-22 for loads, NDS 2024 for timber

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Which published standards VS-04's engineering checks use. Sub-question 2 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) §8.6, within [D129](D129-vs04-system-estimated-loads-and-member-strength.md). Approved as recommended.  
**Resolves in part:** open question 5, for the **load standard and edition** that the checks use. Jurisdictional applicability stays open.

## Decision

- **Loads:** ASCE/SEI 7-22 (*Minimum Design Loads and Associated Criteria for Buildings and Other Structures*): the live loads, the snow load procedure from the site's ground snow load, and the load factors and combinations, which are the "appropriate safety margins" of D129.
- **Timber:** the 2024 *National Design Specification for Wood Construction* (NDS 2024) and its design value supplement: reference design values per species and grade, adjustment factors, and member strength methods.
- **A calculation basis, not a code claim.** The standards are the method the checks follow. No output says that a standard is the code that applies to a site, or that a design complies with it. Jurisdictional applicability (which code, if any, governs a given site) stays open (open question 5). Every result names the standard and edition it used (item 14).
- **Versioned with the method:** a later edition is a new method version, as `parallel-path-1` can be replaced (D071).

## To verify in `ANL-001`

- That NDS 2024 is the edition the 2024 model codes pair with ASCE 7-22, against the publishers' own pages.
- That Vermont's Fire and Building Safety Code exempts owner-occupied single-family homes, against the official code (D129, rationale).
- Strength design (LRFD) or allowable stress design (ASD): a method detail for the task file.

## Rationale

- ASCE 7-22's ground snow loads are site-specific and reliability-targeted, and its case-study regions, where a site-specific study is required, shrank by more than 90% from ASCE 7-10 and 7-16 and now lie only above the highest local snow stations (STRUCTURE magazine, "Ground Snow Loads for ASCE 7-22" and "Snow and Rain Loads in ASCE 7-22"). Under ASCE 7-16, much of mountainous New England was a case-study region, so many Vermont sites would have been `unsupported`.
- ASCE 7-22's values are available electronically through ASCE's Hazard Tool, which has an API (its terms are sub-question 4).
- NDS is the US standard for timber design, including heavy sawn sections like those of the Reference House 001 frame.
- The prescriptive residential code's span tables are for light-frame construction; a heavy timber frame is engineered design.

## Alternatives considered

- **ASCE 7-16 with NDS 2018,** the editions behind the 2021 model codes and more widely adopted today: they leave large case-study areas in Vermont, which the checks would have to report as `unsupported`.

## What this does not decide

How the site is given, the source and licensing of site loads and design values, and which load types are in scope (sub-questions 3–5 of vs-04.md §8.6).
