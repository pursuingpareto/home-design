# D146 — VS-04 the AI's context says nothing about the site

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Whether the AI's context says that a project's site is set. Proposal 4 of [SITE-001](../../implementation/tasks/SITE-001.md) (§10, §16), within [D131](D131-vs04-private-site.md) and [D096](D096-vs03-what-the-ai-sees.md). Approved as recommended.  
**Refines:** D131's "The AI receives neither the coordinates nor the derived site values, only whether a site is set".

## Decision

- **Nothing about the site is in the AI's context:** not the coordinates, not the looked-up values, and not whether a site is set. The context format stays `ai-context-1`, and `build_context` stays a pure function of the snapshot.
- D131's "only whether a site is set" is read as the most the AI may receive, not something it must.
- ai-proposals.md §3's "Never in the context" names the site, and a test with sentinel coordinates and values shows none reaches the context (AC4-11).

## Rationale

- No current use needs it: the AI never reports check results ([D140](D140-vs04-ai-and-ready-made-alternatives.md)), and whether a site is set changes no command it can propose.
- Adding it would change the context format, its golden file, and `build_context`'s input.

## Alternatives considered

- **A `site_set` flag** in a new format `ai-context-2`, so the AI can tell the user to set a site when asked about snow; `build_context` would take the flag beside the snapshot.
