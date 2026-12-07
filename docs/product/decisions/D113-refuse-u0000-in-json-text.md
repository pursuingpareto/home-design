# D113 — Refuse U+0000 in JSON text

**Status:** Confirmed  
**Date:** 2026-12-07  
**Scope:** JSON strings and object keys containing U+0000, which the strict parser accepts but PostgreSQL `text` and `jsonb` cannot store. Today a section label, a price book's text, a rejected command's audit row, or a proposal's `request_text` that contains it fails with 500 `INTERNAL` on PostgreSQL after the work is done, while the memory store accepts it. Chosen as the recommendation of [API-003](../../implementation/tasks/API-003.md) §13 (proposal 1).

## Decision

- **The parser-level scan refuses U+0000** in any string value or object key, at any depth, beside lone surrogates, duplicate keys, and non-finite numbers ([MODEL-001](../../implementation/tasks/MODEL-001.md) §5.1).
- **Every JSON request body** with U+0000 is refused with 422 `VALIDATION_FAILED` after authentication and authorization and before any service call. Nothing is done: no engine call, no request counted against the AI limit ([D104](D104-vs03-request-limit-counts-requests.md)), no record ([D112](D112-vs03-audit-of-requests-and-decisions.md)), no audit row.
- **Snapshots** with U+0000 are invalid at stage 1. This covers each candidate a command produces, so a command sent without HTTP fails before anything is stored.
- **Engine replies** follow the same rule (API-003 proposal 3): U+0000, and the lone surrogates the client path already refuses, make a reply malformed ([D097](D097-vs03-invalid-partial-unsupported.md)).
- Other characters are unchanged. Other control characters store correctly, and rules for them, if any, are a separate product question.

## Rationale

- One check covers every route, present and future, and every snapshot. It runs before any work and returns a client error that names the field.
- No user need for U+0000 is known, and nothing stored can contain it today, so no data migration is needed.

## Alternatives considered

- **Store it escaped, or as `bytea`:** keeps any input, but every column and reader must agree on the encoding, and `jsonb` operators and fingerprints would see a different text than the client sent.
- **Strip or replace it silently:** changes the client's input without saying so, along with `command_hash` and idempotency.
- **Refuse it per stored field:** misses object keys, fields added later, and whole rejected commands stored in audit rows.
- **Refuse it in the PostgreSQL store only:** the stores still disagree, and the proposal route still calls the engine and counts the request first.
