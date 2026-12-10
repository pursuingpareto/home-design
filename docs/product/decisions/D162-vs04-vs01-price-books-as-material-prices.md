# D162 — VS-04 stored VS-01 price books are read as material prices

**Status:** Confirmed  
**Date:** 2026-12-10  
**Scope:** How a price book stored in VS-01's shape (one point price per line) is read once the overrides separate material and labor. Proposal 4 of [EST-002](../../implementation/tasks/EST-002.md) (§18), approved as recommended.

## Decision

- A VS-01 row's `unit_price_minor` is read as a **material price of zero width**, marked "your price"; the line's labor comes from the price table, or is missing.
- The price-book route accepts only the new shape, and the browser's form writes the new shape. Stored versions are never rewritten (append-only).

## Rationale

- VS-01's estimate priced materials only (vs-04.md §1), so an owner's entered prices keep the meaning the VS-01 panel gave them.

## Alternatives considered

- **Read as all-in prices** (labor included): suits an all-in quote, but VS-01 never asked for labor, so most entries are material prices and labor would be dropped.
- **Ignore VS-01 books:** the owner's entered prices would silently disappear.
