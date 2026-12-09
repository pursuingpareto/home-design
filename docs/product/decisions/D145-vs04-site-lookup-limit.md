# D145 — VS-04 a limit on site lookups

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** How many site-load lookups an owner may make. Proposal 3 of [SITE-001](../../implementation/tasks/SITE-001.md) (§6.1, §16), within [D132](D132-vs04-site-loads-and-design-value-sources.md) and [D143](D143-vs04-site-lookup-failures-and-repeats.md). Approved as recommended.

## Decision

- **10 lookups per actor per hour** by default, configurable (`HOMEDESIGN_SITE_LOOKUPS_PER_HOUR`).
- **What counts:** a set that makes at least one external call. Reused results (D143) and services configured as `none` do not count, as [D104](D104-vs03-request-limit-counts-requests.md) counts only requests that reach the engine.
- **Over the limit:** 429 `SITE_LOOKUP_LIMITED` with `Retry-After`, and **nothing is stored**, so the previous site stays.
- **How:** an in-memory sliding window per process, like the AI's limiter; it resets on restart, and a shared limiter waits for hosting (open question 8).

## Rationale

- Every lookup spends the license's monthly allowance, which all users share (ASCE's sample reply shows "69/1000"), and a set can take up to 20 s; without a limit one owner moving the pin repeatedly could spend it.

## Alternatives considered

- **No limit,** relying on reuse: simplest, but one owner can spend the shared allowance.
- **Store the site as `not_available` / `limited`** instead of refusing: the pin moves, but the site has no load until set again.
- **A project-wide monthly cap** matched to the license: closer to cost, but unknown until the license is priced.
