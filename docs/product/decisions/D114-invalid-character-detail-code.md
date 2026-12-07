# D114 — The `INVALID_CHARACTER` detail code

**Status:** Confirmed  
**Date:** 2026-12-07  
**Scope:** The detail reported when [D113](D113-refuse-u0000-in-json-text.md) refuses U+0000. Chosen as the recommendation of [API-003](../../implementation/tasks/API-003.md) §13 (proposal 2).

## Decision

- A new stage-1 detail code, **`INVALID_CHARACTER`**, under `VALIDATION_FAILED` (422): a string or object key contains U+0000, which the project does not accept.
- `path` follows the lone-surrogate rule: the string's own path for a value, and the object's path for a key ([D036](D036-error-path-syntax.md)). The detail has no `value`.
- A string with both a lone surrogate and U+0000 gets one detail: the lone surrogate's `MALFORMED_JSON`.
- In an engine reply, the same finding is `ai`'s `MALFORMED_REPLY` at the string's path, as for any malformed reply (ai-proposals.md §2.2).

## Rationale

- The text is valid JSON and I-JSON, so `MALFORMED_JSON` ("not valid UTF-8 JSON") would describe it wrongly. A separate code lets a client tell one bad character from a broken body.
- Adding a code is backward compatible ([D035](D035-validation-stages-detail-codes.md)). Detail codes are not enumerated in the OpenAPI document, so no generated types change.

## Alternatives considered

- **Reuse `MALFORMED_JSON`**, as lone surrogates do: no new code, but its meaning must widen, and clients cannot tell the two cases apart.
- **A wider text-policy code now** (for example `DISALLOWED_TEXT`): names a policy that does not exist yet.
