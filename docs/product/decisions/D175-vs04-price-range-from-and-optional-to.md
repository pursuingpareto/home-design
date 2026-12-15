# D175 — VS-04 entering a range: From and an optional To

**Status:** Confirmed  
**Date:** 2026-12-14  
**Implemented:** [UI-006](../../implementation/tasks/UI-006.md) (2026-12-14).  
**Scope:** How the owner's price and carbon-factor editors ask for a low–high range. Proposal 3 of [UI-006](../../implementation/tasks/UI-006.md) (§9.2, §17), approved as recommended.  
**Refines:** [D136](D136-vs04-cost-by-category.md) and [D137](D137-vs04-embodied-carbon.md) (overrides are ranges).

## Decision

- **Each amount is two fields, From and To.** To is optional (placeholder "same"); a blank To stores a zero-width range (low = high), D136's point price.
- **A To below From is refused in the form** ("To must be at least From") before the request; the server still validates everything ([D028](D028-pydantic-authoritative-schema.md)).
- Money is typed in dollars per the line's display unit and converted to the stored unit; carbon factors are typed in kg CO2e per m³, per kg, or each and stored as grams.

## Rationale

- A homeowner usually holds one quote, sometimes two: a single price is one field, and a second quote is one more, with errors pointing at a field.

## Alternatives considered

- **One field accepting "250" or "200–300":** compact, but needs parsing of dashes and "to", and errors point at text, not a field.
- **Single prices only:** simplest, but an owner with two quotes cannot say so, and D136 gives overrides ranges.
- **Low and High both required:** explicit, but most owners would type the same number twice.
