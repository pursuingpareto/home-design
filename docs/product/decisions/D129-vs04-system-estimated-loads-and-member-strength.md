# D129 — VS-04 engineering checks: system-estimated, site-informed loads and member strength

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** How far VS-04's bounded engineering checks go, and who supplies their inputs. The product owner's direction on proposal 2 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) (§8.0), with sub-question 1 of §8.6, within [D128](D128-vs04-slice-boundary.md). None of the drafted options E1–E4 was adopted.  
**Partially reopens:** open question 5 (load inputs) and open question 6 (site data), which the roadmap had held while unresolved. The product owner chose to address them for VS-04; the standards, the site, and the data source are settled by later decisions (§8.6, sub-questions 2–5).

## Decision

- **The user is an ordinary layperson** with no engineering expertise. The user **does not specify loads** or design values.
- **The system estimates the design loads,** with appropriate safety margins (the load factors and combinations of a named load standard).
- **The loads are geographically informed:** they come from the site's location, so where the site gets snow, the snow load is part of the check.
- **Checks go as far as member strength:** each member's capacity, from design values that the system supplies for its species and grade, is compared against the factored loads. Results use proposal 3's words; nothing says adequate, safe, or compliant.
- **Anything outside the supported set is `unsupported`** with its reason (FR-07): for example a site outside the covered area, a material with no known grade, or a member type with no supported method.
- **Still automated and preliminary** (D006, principle 7, AC-08): every result is labeled as an automated estimate that a licensed professional has not reviewed. Professional verification stays VS-06's.

## Rationale

- A layperson cannot choose design loads, and loads or forces alone mean nothing to one. A safety margin matters only against a capacity, so the check reaches member strength.
- Snow governs roof design in much of the first target jurisdiction (D005), so a check without the site's snow load would not answer the question a homeowner asks.
- Vermont's state building code does not reach owner-occupied single-family homes (to be verified against the official code in the standards decision), so the product cannot lean on a local review to supply loads; a named national standard gives the method, without any claim that it is the applicable code.

## Consequences

- **Reopened in part:** the load-input part of open question 5 (a named load standard and edition) and the site-data part of open question 6 (ground snow loads by location, and timber design values). Jurisdictional applicability stays open: no output says which code applies to a site or that a design complies.
- **New inputs the model lacks:** the site's location, and the grade of each timber material (`null` on Reference House 001).
- **The largest misreading risk** of the drafted options (E3's) now applies; proposal 3's wording and item 11's labels carry it.
- **Proposals 4, 5, and 10** assumed the user fills in prices and carbon factors; the layperson assumption is revisited when they are reached (§8.6, sub-question 6).

## Alternatives considered

- **E1–E4 of the draft** (load-free checks; declared loads with demands only; declared loads and design values with ratios; framework only): each needed the user to supply engineering inputs or gave a layperson nothing to act on.
- **Loads and forces only,** with system-estimated loads: smaller and harder to misread, but it mostly serves an engineer.

## What this does not decide

The load and timber design standards and their editions, how the site is given, the source and licensing of site loads and design values, and which load types are in scope (gravity only, or wind and seismic too). These are sub-questions 2–5 of vs-04.md §8.6.
