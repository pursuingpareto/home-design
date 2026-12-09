# D143 — VS-04 the site lookup: a failed lookup, and setting the site again

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** What setting a project's site stores when its site-load lookup fails or is not configured, and when a lookup is repeated. Proposal 1 of [SITE-001](../../implementation/tasks/SITE-001.md) (§6.1, §16), within [D131](D131-vs04-private-site.md) and [D132](D132-vs04-site-loads-and-design-value-sources.md). Approved as recommended.  
**Refines:** D132's "one lookup, when the site is set".

## Decision

- **A set always stores the site,** whatever the lookup gives. A result the lookup could not get (no service configured, the service failed, or no usable value) is stored as `not_available` with its reason, never as a number.
- **Setting the site again repeats only what is missing.** A result is looked up again only if the point changed or that result is `not_available`; a `found` or `unsupported` result for the same point is reused, with no call and nothing counted against the limit (D145).

  | Stored result for this point | Set again with the same point | Set with another point |
  |---|---|---|
  | `found` or `unsupported` | reused | looked up |
  | `not_available` (any reason) | looked up | looked up |

- **No retry route and no background retries.** "Try again" in the browser is the same set.

## Rationale

- Without the ASCE license, every production snow lookup is `not_configured`; refusing to store a site without a load would block every owner until the license exists, and an outage would block a set.
- Repeating only what is missing lets a license obtained later fill in sites set before it, and never fetches a found load twice for one point.

## Alternatives considered

- **Refuse to store a site unless the snow lookup succeeds** (503): the site and its load always come together, but no site can be set before the license, and an outage blocks the owner.
- **A separate "look up again" route:** explicit, but one more route for what a repeated set already does.
- **Retry in the background:** no user action, but it needs a worker (none exists, open question 8) and keeps the coordinates queued.
