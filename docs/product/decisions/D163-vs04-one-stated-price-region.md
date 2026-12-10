# D163 — VS-04 one price region, stated beside every price

**Status:** Confirmed  
**Date:** 2026-12-10  
**Scope:** How the estimate handles [D135](D135-vs04-system-supplied-prices-and-factors.md)'s regional tables while the site stays private ([D131](D131-vs04-private-site.md)). Proposal 5 of [EST-002](../../implementation/tasks/EST-002.md) (§18), approved as recommended.

## Decision

- **One price table region for every project,** stated beside every price (for example "Vermont prices", or "Test region" for the test table).
- **The estimate reads nothing of the site.**
- When a second region's table exists, a later task chooses the table by a derived region value from the site, never the coordinates, as the checks read the snow load.

## Rationale

- With one region there is nothing to choose; reading the site would add a new site field and an input to the estimate for no change in figures.
- Stating the region keeps a project elsewhere from mistaking the prices for its own.

## Alternatives considered

- **Read a derived region from the site now:** a new `SiteInputs` field and lookup, with one region to choose from.
- **Warn when the site is outside the region:** needs the same field.
