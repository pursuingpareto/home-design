# D132 — VS-04 sources: the ASCE Hazard Tool for site loads, a cited NDS table for design values

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Where VS-04's site loads, site elevation, and timber design values come from, and their licensing. Sub-question 4 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) §8.6, within [D129](D129-vs04-system-estimated-loads-and-member-strength.md)–[D131](D131-vs04-private-site.md). Approved as recommended.  
**Resolves in part:** open question 6, for site snow loads and timber design values, subject to the licenses below.

## Decision

### Site loads

- **The ASCE Hazard Tool API** supplies ASCE 7-22's ground snow load for the site, under a license the product owner obtains from ASCE. It is called behind a provider-neutral interface, so it can be replaced (AGENTS.md principle 5).
- **One lookup, when the site is set** (D131): the server sends the coordinates once and stores the result with the private site (ground snow load and elevation). Elevation comes from the same reply if it reports the elevation it used, otherwise from USGS's public elevation query.
- **Analyses never call out.** They read the stored values, so they are deterministic and run offline and in CI.
- **Disclosed:** sending the coordinates to ASCE (and USGS, if used) is disclosed with the map and search providers (D131).
- **Without a license or a reply,** a project's site loads are "not available" and its checks are `inputs missing`, never an invented number. Development and CI use a recorded stand-in, as the AI uses its scripted engine (D095).
- **Case-study sites:** where the Hazard Tool reports "Case Study" for the ground snow load, the checks are `unsupported`: "this site needs a site-specific snow study".

### Timber design values

- **A small, versioned table in the repository** holds the NDS 2024 Supplement's reference design values for only the species, grades, and size classes the catalog uses, each value with its table and page citation.
- **Real values are committed only after the product owner confirms AWC's permission** to reproduce them in the product. Until then, tests use plainly marked test values (proposal 10's pattern), and real projects' strength checks are `inputs missing`.

## For the product owner

- Obtain the ASCE Hazard Tool API license: pricing, usage limits, use on behalf of each customer, storing results, and whether the 2017 multi-user terms still apply.
- Confirm AWC's permission to reproduce the needed NDS 2024 Supplement values in the product.

Neither blocks drafting or implementing VS-04: both have stand-ins, and the checks say "inputs missing" without them.

## Rationale

- The Hazard Tool is ASCE's own electronic source for ASCE 7-22's site-specific values (D130), and structural software vendors reportedly use its API to fill in location-based parameters.
- One lookup per site keeps the external call, its cost, and the coordinates' exposure to the moment the owner sets the site, and keeps analyses reproducible.
- A small cited table is all the catalog needs, and the citations let a reviewer check every value.
- What was found (2026-12-09): every API request needs a key, and pricing and limits come from ASCE Publications; the tool is provided "as is", with users assuming the risks of its use; a 2017 multi-user license was nonexclusive, revocable, and nontransferable. AWC sells the NDS 2024 with its Supplement and appears to offer a free view-only version; nothing found covers reproduction in software.

## Alternatives considered

- **A precomputed Vermont snow table** from Hazard Tool lookups on a grid: no call per site, but bulk redistribution is even less likely to be licensed, and a grid loses the elevation detail.
- **The owner reads the ground snow load from ASCE's free web tool and types it in:** no license, but it contradicts D129's layperson direction. A possible stopgap later.
- **Another design-value source:** none is equivalent to NDS 2024, which D130 chose.

## What this does not decide

Which load types and members are in scope, dead loads, and the grade assumed when a material has none (sub-question 5 of vs-04.md §8.6).
