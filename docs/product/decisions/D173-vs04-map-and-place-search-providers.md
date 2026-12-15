# D173 — VS-04 the map and the place search: Leaflet, providers by configuration, OpenStreetMap in development only

**Status:** Confirmed  
**Date:** 2026-12-14  
**Implemented:** [UI-006](../../implementation/tasks/UI-006.md) (2026-12-14).  
**Scope:** How the browser shows the map and the place search for picking the house's site. Proposal 1 of [UI-006](../../implementation/tasks/UI-006.md) (§5.2, §17), approved as recommended.  
**Refines:** [D131](D131-vs04-private-site.md) ("a layperson picks the house's spot on a map, with a place or address search to get there").

## Decision

- **Library: Leaflet 1.9.4,** one new runtime dependency, pinned exactly, with its CSS bundled locally (never from a CDN). A raster map with a draggable pin.
- **Providers come from build-time configuration** (the tile URL and attribution, the search kind and URL). **Without configuration, the map and the search are off,** and the site dialog offers typed coordinates only, so nothing is sent to a provider nobody chose.
- **Development uses OpenStreetMap's tiles and Nominatim,** set by `scripts/dev.sh` and the README, within their usage policies: the search runs only when submitted (no autocomplete), at most one request per second, with results cached. The search box says a town or road near the house is enough, so the street address need not be sent, as both policies ask ("do not submit personal or confidential data"). Neither provider receives the pin's position from this product.
- **Typed coordinates are always available,** with or without the map.
- **Production providers are chosen with hosting** (open question 8): which provider, its terms on addresses and retention, and whether satellite imagery is added. Until then a deployed server has the map off unless configured.

## Rationale

- Leaflet does panning, zooming, touch, and keyboard access in a small dependency, which is all the pick needs.
- Off-by-default configuration keeps the choice of who sees an owner's searches and map views an explicit one, and lets production follow hosting without a code change.
- OpenStreetMap and Nominatim are free and adequate for development; their policies (no SLA, withdrawable, no personal data) rule them out as a production default.

## Alternatives considered

- **MapLibre GL with a commercial vector provider:** sharper maps and satellite imagery, but a larger dependency and an account, a key, and a cost before hosting is decided.
- **Satellite imagery as a second layer now:** the easiest way to find a roof; its terms need reading. It can be added later as one more tile setting.
- **Typed coordinates only:** rejected by D131 as error-prone for a layperson.
- **A hand-written tile viewer:** no dependency, but about a week of work Leaflet already does.
- **Search off by default in development too:** stricter about OSM's personal-data rule; not chosen, given the town-or-road hint.
