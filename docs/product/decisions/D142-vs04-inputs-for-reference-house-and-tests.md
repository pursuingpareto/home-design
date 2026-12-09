# D142 — VS-04 inputs for Reference House 001 and the tests

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Where VS-04's inputs come from for the reference house and the tests, and whether VS-04's completion waits for real values. Proposal 10 of the [VS-04 scope proposal](../../implementation/acceptance-tests/vs-04.md) (§16), revised for [D132](D132-vs04-site-loads-and-design-value-sources.md) and [D135](D135-vs04-system-supplied-prices-and-factors.md) and approved as recommended.

## Decision

- **The template ships no values in the model.** Prices, carbon factors, and design values live in the system's tables (D132, D135), and the site is private project data ([D131](D131-vs04-private-site.md)). The reference house shows "Missing information" until the tables have rows and a site is set.
- **Tests use plainly marked test data:** test price, carbon, and design-value tables (`source: "Test values, not real data"`), and a test site at a public landmark's coordinates with a recorded stand-in reply for its site loads, also marked as test values. The hand calculations (item 14) use the same data, so every check, estimate, and comparison runs end to end in CI.
- **VS-04 is complete when it works on test data,** not when real values exist. The real tables, the ASCE Hazard Tool license, and AWC's permission are the product owner's, tracked in the roadmap as an open item.
- **A data readiness list** reports which of the reference house's lines and checks still lack real values, so the product owner can see what is left to source.
- **A real demonstration** follows once the product owner supplies values; each set of values is recorded in a decision, as D072 was.

## Rationale

- Completion should not hang on licenses and sourcing outside the code; test data exercises every path the real data will.
- Plainly marked test values cannot be mistaken for real ones, unlike illustrative values on screen.

## Alternatives considered

- **Complete only once the reference house has real values,** as AC3-11 waited for the first live evaluation run: a stronger finish, but tied to licenses and sourcing.
- **Illustrative values in the tables:** a useful demonstration, but numbers on screen look real, contrary to D135's "never a guess".
