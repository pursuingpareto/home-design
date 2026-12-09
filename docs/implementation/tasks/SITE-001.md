# SITE-001 — The private site and its one site-load lookup

**Status:** Done (2026-12-09); implementation notes in §18. Agreed (2026-12-09). Proposals 1–4 were decided as recommended, one at a time ([D143](../../product/decisions/D143-vs04-site-lookup-failures-and-repeats.md)–[D146](../../product/decisions/D146-vs04-ai-context-without-the-site.md)), and routine items 5–13 were approved together. Drafted the same day.  
**Owner module:** `site` (new): the site-load and elevation provider interfaces, the ASCE Hazard Tool adapter, the USGS elevation adapter, the stand-ins, the lookup, its settings and limit, and the derived values analyses read; `project` (the site table, store methods, and the site service); `api` (the routes, wiring the providers into the application)  
**Slice:** VS-04 ([vs-04.md](../acceptance-tests/vs-04.md), agreed 2026-12-09)  
**Depends on:** nothing new (vs-04.md §19). It builds on API-001's strict bodies and errors, D050's owner-only access, and the price book's pattern of project data outside the snapshot ([EST-001](EST-001.md) §5).  
**Unblocks:** `ANL-001` (it reads §8's derived values), `UI-006` (the map, the disclosure, and the site panel), then `TEST-005`

## 1. Objective and user-visible behavior

Give a project a **private site**: the house's latitude and longitude, stored per project outside the model and owner-only ([D131](../../product/decisions/D131-vs04-private-site.md)), with **one site-load lookup** when it is set ([D132](../../product/decisions/D132-vs04-site-loads-and-design-value-sources.md)): ASCE 7-22's ground snow load for the site, from the ASCE Hazard Tool API, and the site's elevation. Analyses later read only the **derived values** (§8), never the coordinates.

After this task:

- the owner can set, read, replace, and delete a project's site through the API (§6); setting it creates no revision, operation, or artifact;
- setting it looks up the ground snow load and the elevation once, through replaceable provider interfaces (§7), and stores the result with the site; a failed, unconfigured, or case-study lookup is stored as such, never as a number (§7.3);
- development and CI use stand-ins with plainly marked test values, including D142's test site (§7.5); the ASCE adapter is built and tested against replies written from ASCE's documentation, and runs for real once the product owner holds the license;
- the coordinates appear in no snapshot, revision, operation, artifact, log line, error, or AI context (§9), and a status route names the services that receive them, for the disclosure (§6.5, §11);
- `docs/architecture/analysis.md` is started with the site and the lookup (§12), as AI-001 started ai-proposals.md.

**User-visible behavior:** none in the browser yet: the map and the site panel are `UI-006`'s. No check reads the site until `ANL-001`.

## 2. Inputs and governing documents

- [vs-04.md](../acceptance-tests/vs-04.md): §5, §7 items 11–18 (especially 13, 15, 16), §8.6 sub-questions 3–4, §16, §17 (AC4-01, AC4-06, AC4-11, AC4-12, AC4-14, AC4-15), §18, §19.
- Decisions:
  - [D131](../../product/decisions/D131-vs04-private-site.md) (the private site), [D132](../../product/decisions/D132-vs04-site-loads-and-design-value-sources.md) (the ASCE Hazard Tool, one lookup, elevation, the stand-in, case-study sites), [D142](../../product/decisions/D142-vs04-inputs-for-reference-house-and-tests.md) (the test site and its recorded stand-in reply);
  - for context: [D129](../../product/decisions/D129-vs04-system-estimated-loads-and-member-strength.md) (a layperson specifies no loads), [D130](../../product/decisions/D130-vs04-design-standards.md) (ASCE 7-22), [D133](../../product/decisions/D133-vs04-load-and-member-scope.md) (balanced and unbalanced snow from the ground snow load), [D134](../../product/decisions/D134-vs04-result-wording-and-detail-levels.md) ("Missing information", "Not checked");
  - [D026](../../product/decisions/D026-canonical-units-identity-persistence.md) (units), [D029](../../product/decisions/D029-canonical-json-rfc8785.md) (canonical JSON), [D050](../../product/decisions/D050-vs01-authentication-authorization.md) (owner-only), [D056](../../product/decisions/D056-dependency-selectors.md) and [D061](../../product/decisions/D061-vs02-selector-contents.md) (selectors and fingerprints), [D095](../../product/decisions/D095-vs03-ai-engine.md) and [D103](../../product/decisions/D103-vs03-live-key-in-development.md) (off unless configured, recorded replies in CI, opt-in live use), [D096](../../product/decisions/D096-vs03-what-the-ai-sees.md) (what the AI sees), [D104](../../product/decisions/D104-vs03-request-limit-counts-requests.md) (what a limit counts), [D111](../../product/decisions/D111-vs03-ai-unavailable-create-only.md) (a status route for the disclosure).
- [artifacts.md](../../architecture/artifacts.md) §2.3 (external inputs in the fingerprint), §8.2 (the price book's routes and storage); [interfaces.md](../../architecture/interfaces.md) §1, §5, §7, §8; [ai-proposals.md](../../architecture/ai-proposals.md) §3 (the context); [dependencies.md](../../architecture/dependencies.md) §9 (no project content in logs).
- ASCE's and USGS's documentation, read on 2026-12-09 (§3.1).
- Existing code: `project/` (`store.py`, `postgres.py`, `service.py`, `migrate.py`, `migrations/0001`–`0006`), `api/` (`app.py` with `_log_internal`, `routes.py`, `models.py`, `body.py`, `settings.py`), `ai/` (`settings.py` and `limits.py` as patterns), `scripts/dev.sh`.

## 3. What the services take and return

### 3.1 Sources (read 2026-12-09)

- **ASCE Hazard Tool API, OpenAPI document** ([api-hazard.asce.org/docs/assets/openapi.yml](https://api-hazard.asce.org/docs/assets/openapi.yml), version 1.0.0): `GET https://api-hazard.asce.org/v1/snow`; query `lat` and `lon` (numbers, required), `standardsVersion` (`7-10`, `7-16`, `7-22`, required), `riskLevel` (1–4, required for snow); the key in the query parameter `token`. No elevation parameter. Errors are JSON `{code, message, requestId?}`: 400 bad parameters, 401 token missing or not recognized, 404 bad path, 429 monthly allowance or request rate exceeded (plain-text body, `Retry-After`), 500/502/503/504 server or upstream failures (retry 502–504 with backoff; may be HTML). The monthly quota resets on the 1st and counts successful requests only. `GET /v1/health-check` needs no token. It does not describe the snow reply's body.
- **ASCE Hazard Tool API page** ([asce.org/…/asce-hazard-tool/api](https://www.asce.org/publications-and-news/asce-hazard-tool/api)): every request needs a key from the Hazard Tool Account Manager; pricing and higher limits from ASCE Publications; a monthly maintenance window (last Tuesday, 5–9 AM Eastern); coverage of the contiguous United States, Alaska, Hawaii, Puerto Rico, Guam, American Samoa, and the U.S. Virgin Islands. Its sample snow reply (7-22, `riskLevel=3`, run 2024-04-30) has `requestInfo` (with `url`, which echoes the request, and `currentMonthlyRequestNumber`, "69/1000") and `snow` with `noSnowFeatures`, `isNewHampshire_7_16`, `state`, and `snowResults` as an array of `{key, value}`: `mri20yr` "12.4404", `elevation` "1045.11", `winterWind` 0.35, `alaska` null, `riskCategory3` "40.8318". Values are strings or numbers. Its error list (500 for a bad key or an exceeded limit) disagrees with the OpenAPI document (401, 429); the adapter follows the OpenAPI document, which a live probe confirmed for a missing token (401, `{"code":401,"message":"Token required"}`).
- **"Hazard Tool API Documentation" PDF** ([asce.org/…/hazard-tool-api-documentation.pdf](https://www.asce.org/-/media/asce-images-and-files/publications-and-news/hazard-tool/hazard-tool-api-documentation.pdf), dated 2025-02-04): for snow, inputs are coordinates, the standard version, and the risk category. For **7-22**: `riskCategoryXX` is the ground snow load in lb/ft² for the risk category requested; `mri20yr` the 20-year value; `winterWind` the winter wind parameter. For **7-22 in Alaska**: `attributes.Value1`–`Value4` and `attributes.Notes`; when Notes reads "Case Study", a site-specific case study is required and the load is given as "0", "which should be understood as 'N/A'"; "See Details" carries a warning about local statutory values and an increase of 15% per 100 ft above the cited elevation in some places. "Case Study" in `Display_1` is documented for **7-10 and 7-16** only. **No elevation field is documented.**
- **ASCE Hazard Tool terms** ([asce.org/…/asce-hazard-tool/terms](https://www.asce.org/publications-and-news/asce-hazard-tool/terms)): provided "as is"; users assume all risks and should confirm output with the local authority having jurisdiction. Nothing on API use, storing results, or use on behalf of customers (D132's license questions stay the product owner's). The [about page](https://www.asce.org/publications-and-news/asce-hazard-tool/about) says the tool "incorporates elevation data from the USGS National Map".
- **USGS Elevation Point Query Service** ([epqs.nationalmap.gov/v1/docs](https://epqs.nationalmap.gov/v1/docs), OpenAPI 3.0.1, version 1.0.0): `GET https://epqs.nationalmap.gov/v1/json?x=<lon>&y=<lat>&wkid=4326&units=Meters&includeDate=false`, no key. Reply `{location: {x, y, spatialReference}, locationId, value, rasterId, resolution}`; `value` is the elevation in the units asked for. Probed live at public landmarks: `value` came back as a **string** in meters (`"165.691101074"` at the Vermont State House) and a number in feet; a point in the open Atlantic returned HTTP 200 with a plain-text error body under a JSON content type; a coastal water point returned `"0.000000000"`.

### 3.2 What follows

- **The request is fixed:** `standardsVersion=7-22` (D130) and `riskLevel=2`. A single-family house is ASCE 7-22 Risk Category II (Table 1.5-1: buildings not in Categories I, III, or IV), and in ASCE 7-22 the ground snow load depends on the risk category, so the one value requested is Category II's (`riskCategory2`). A change of category or edition is a new adapter version.
- **The token travels in the URL,** and ASCE's reply echoes the URL with the coordinates and the token (`requestInfo.url`). Neither the URL nor the raw reply may be logged or stored (§9).
- **Elevation is not in ASCE's documented reply,** so by D132's rule ("from the same reply if it reports the elevation it used, otherwise from USGS's public elevation query") it comes from USGS (§7.4). The sample's undocumented `elevation` ("1045.11") is close to USGS's elevation of the same point in meters (1,014.6 m; 3,328.8 ft), so it is probably meters from a coarser dataset, but neither its unit nor its meaning is stated.
- **How 7-22 reports a case-study site in the contiguous United States is not documented.** The adapter recognizes "Case Study" wherever it appears (proposal 2), and the license work confirms it (§15).

## 4. Scope

**In scope**

- The `site` module: provider interfaces, the ASCE and USGS adapters, the stand-ins, the lookup, settings, and the lookup limit (§7, §8).
- Migration `0007_site` and store methods in both stores (§5).
- The site service and routes: set, read, delete, and the lookup status route (§6).
- The derived values for analyses and their fingerprint fragment (§8).
- Privacy: no coordinates outside the site table and the owner's site routes (§9); the disclosure text (§11); the AI exclusion in ai-proposals.md (§10).
- OpenAPI, generated types, and documents (§12).

**Non-goals (later tasks)**

- Any check, load, or artifact that reads the site (`ANL-001`); the "Missing information" and "Not checked" wording in results (`ANL-001`, D134).
- The map, the place search, their providers and disclosure, and the site panel (`UI-006`).
- Alternatives sharing the site (D131) needs nothing here: the site is per project, and alternatives are the project's (`ALT-001`).
- The golden scenario's site, traceability, and budgets (`TEST-005`).
- Wind, seismic, or any hazard besides ground snow (D133); the 20-year value and the winter wind parameter, which D133's balanced and unbalanced snow do not need (they are dropped by the adapter; a later method version may add them).
- Sharing designs (VS-06; D131's constraint is kept, since the site is never in the design).

## 5. Storage (migration `0007_site`)

The site is project data outside the snapshot (D131), like the price book, but **replaceable and deletable**: no append-only triggers, no history, no tombstone.

| Column | Type | Meaning |
|---|---|---|
| `project_id` | `uuid` PK → `projects` | One site per project |
| `latitude`, `longitude` | `double precision` | As sent (§6.1); checks: latitude in [−90, 90], longitude in [−180, 180] |
| `set_by` | `uuid` | The owner who set it (D050) |
| `set_at` | `timestamptz` | When it was last set |
| `lookup` | `jsonb` | The stored results, `{snow, elevation}` (§8.1), without coordinates |

- **Replace** is an `UPDATE` (or `INSERT … ON CONFLICT`); **delete** is a `DELETE` of the row. Both run with the project's row lock, as price-book writes do.
- **Store methods,** with the same contract tests for both stores: `get_site(project_id)`, `put_site(row)`, `delete_site(project_id)` (returns whether a row existed). The memory store keeps the site in the transaction copy, so a rollback behaves as PostgreSQL's.
- **Numbering (item 6):** vs-04.md §18 says "Migration `0007`: site, overrides, targets, alternatives". An applied migration is never edited (`migrate.py` records each file's name once), so each VS-04 task that adds tables adds its own file: this task `0007_site.sql`, and `EST-002`, `ENV-001`, and `ALT-001` the next numbers. §18 is read as "VS-04's migrations, from `0007`".
- **What deletion does not reach:** PostgreSQL keeps a deleted row's bytes until vacuum, and the write-ahead log and backups keep them under the hosting's retention. That is a hosting question (open question 8) and is recorded as a limitation in the roadmap; nothing in the application keeps a copy.

## 6. The site service and routes

All under `/api/v1`, authenticated, owner-only (D050: another actor gets 404). Routes stay "parse, authenticate, authorize, call, map" (API-002 §15).

### 6.1 Set: `PUT /api/v1/projects/{project_id}/site`

Body, parsed strictly (API-001 §5), both keys required, unknown keys rejected:

```json
{"latitude": 44.2622, "longitude": -72.5809}
```

- Each a JSON number, finite (the strict parser refuses `NaN` and `Infinity`): `WRONG_TYPE` otherwise; latitude outside [−90, 90] or longitude outside [−180, 180] is `OUT_OF_RANGE` at that key. Stored as sent; no rounding.
- **Order:**
  1. Authenticate, authorize (401, 404); parse (415, 422).
  2. **Read** the stored site (no lock). Decide, per result (`snow`, `elevation`), whether to look it up again (proposal 1, D143).
  3. If any external call will be made, check the lookup limit (proposal 3, D145).
  4. **Look up**, outside any transaction, both results in parallel, each within its deadline (§7.6). Lookups never raise for provider failures: they return `not_available` (§7.3).
  5. **Store** (one transaction, project row locked): replace the row with the coordinates, `set_by`, `set_at` = now, and the results. The last request to store wins, also against a concurrent delete.
  6. Respond **200** with the site (§6.2) and `"looked_up": ["snow", "elevation"]` (the results this request fetched; `[]` when both were reused).
- Setting the site creates no revision, operation, or artifact row, and changes no head (D131).

### 6.2 Read: `GET /api/v1/projects/{project_id}/site`

200 `{"site": … | null}`, the site being:

```json
{"latitude": 44.2622, "longitude": -72.5809, "set_at": "…",
 "snow": {"status": "found", "reason": null, "standard": "ASCE/SEI 7-22", "risk_category": 2,
          "ground_snow_load_kpa": 2.3940129490167923, "reported": {"value": "50", "unit": "psf"},
          "source": {"provider": "standin", "version": "standin-1", "test_values": true}, "retrieved_at": "…"},
 "elevation": {"status": "found", "reason": null, "elevation_m": 150.0, "reported": {"value": "150", "unit": "m"},
               "source": {"provider": "standin", "version": "standin-1", "test_values": true}, "retrieved_at": "…"}}
```

The coordinates leave the server only in this route's and the set route's responses, to the owner.

### 6.3 Delete: `DELETE /api/v1/projects/{project_id}/site`

204, whether or not a site existed (a repeated delete is harmless). The row and its results are gone; analyses that recorded derived values keep them (D131), and those that read the site become stale and say "Missing information" (`ANL-001`).

### 6.4 Errors

| Situation | HTTP | Code | Detail |
|---|---|---|---|
| Missing key, unknown key, not a number | 422 | `VALIDATION_FAILED` | `MISSING_FIELD`, `UNKNOWN_FIELD`, or `WRONG_TYPE` at the key |
| Latitude or longitude outside its range | 422 | `VALIDATION_FAILED` | `OUT_OF_RANGE` at the key, `value` as sent |
| The lookup limit is reached (proposal 3) | 429, `Retry-After` | **`SITE_LOOKUP_LIMITED`** (new) | none; fixed message; nothing stored |
| Unknown project, or another owner's (D050) | 404 | `NOT_FOUND` | none |

A provider failure is never an error of these routes: it is a stored `not_available` result (§7.3), so the site routes never return 503.

### 6.5 Lookup status: `GET /api/v1/site-lookup`

200, authenticated, no project, as `GET /api/v1/ai` (D111): what the browser needs to name the services in the disclosure (§11) and to label test values.

```json
{"snow": {"available": true, "provider": "standin", "provider_name": "Test stand-in", "standard": "ASCE/SEI 7-22", "risk_category": 2, "test_values": true},
 "elevation": {"available": true, "provider": "standin", "provider_name": "Test stand-in", "test_values": true},
 "lookups_per_hour": 10}
```

For the live adapters, `provider_name` is "ASCE Hazard Tool" and "USGS Elevation Point Query Service", and `test_values` is false; for `none`, `available` is false and the names are null.

## 7. The lookup

### 7.1 Interfaces (`site/providers.py`)

Illustrative names; the shapes are the contract.

```python
@dataclass(frozen=True)
class SitePoint:                     # the only type that holds coordinates
    latitude: float
    longitude: float                 # repr shows neither (§9)

@dataclass(frozen=True)
class ProviderIdentity:
    provider: str                    # "asce-hazard-tool", "usgs-epqs", "standin", "none"
    version: str                     # "asce-7-22-rc2-1", "usgs-epqs-1", "standin-1", "none"
    test_values: bool

class SnowLoadProvider(Protocol):
    identity: ProviderIdentity
    def ground_snow_load(self, point: SitePoint, *, deadline: float) -> SnowResult: ...

class ElevationProvider(Protocol):
    identity: ProviderIdentity
    def elevation(self, point: SitePoint, *, deadline: float) -> ElevationResult: ...
```

- **Only adapters know a service** (AGENTS.md principle 5). The rest of the module, `project`, and later `ANL-001` see these types only.
- **Providers do not raise for service failures:** every connection error, timeout, HTTP status other than 200, and reply they cannot read becomes `not_available` with a reason (§7.3). They never put the exception's text, the URL, or the reply body in the result.
- **`deadline`** is an absolute monotonic time, as in `ai` (AI-001 §4.1).

### 7.2 The ASCE adapter (`site/adapters/asce.py`)

- `GET https://api-hazard.asce.org/v1/snow` with `lat`, `lon` (the doubles as sent, shortest round-trip text), `standardsVersion=7-22`, `riskLevel=2`, and `token` (§3.2). One request per lookup; one retry for a connection error or 502–504 if the deadline allows; none for 429 (the allowance is used up or the rate exceeded) or other statuses.
- The reply is read as §3.1's sample shows it: `snow.snowResults` as `{key, value}` pairs, values as strings or numbers. Only `riskCategory2` and, for Alaska, the documented `attributes` fields are read (proposal 2); the rest, `requestInfo` included, is discarded unread.
- The result's `reported` is the value exactly as the reply gave it, as text, with unit `psf`; `ground_snow_load_kpa` is its exact conversion (1 lb/ft² = 4.4482216152605 N / 0.09290304 m², computed in decimal and rounded once to the nearest double), so the stored figure is deterministic and the reported one is kept for the detailed view.

### 7.3 Results and statuses

| `snow.status` | When | `reason` | What `ANL-001` says (D132, D134) |
|---|---|---|---|
| `found` | a ground snow load was read (proposal 2) | null | uses it |
| `unsupported` | the reply says "Case Study", or an Alaska site (proposal 2) | `case_study` or `alaska_local_values` | "Not checked": "this site needs a site-specific snow study" (or the Alaska reason) |
| `not_available` | no provider configured; the service failed; no usable value | `not_configured`, `service_failed`, `limit_at_service`, `no_value`, or `unrecognized_reply` | "Missing information": the site's snow load |

`elevation.status` is `found` or `not_available` with the same reasons except `limit_at_service`. A `found` elevation needs a finite number; a reply whose body is not the documented JSON (as USGS's plain-text 200, §3.1) is `unrecognized_reply`. An elevation that is not available does not stop the snow load from being used: the elevation is shown and recorded, not used in D133's loads.

### 7.4 The USGS adapter (`site/adapters/usgs.py`) — elevation (item 8)

- `GET https://epqs.nationalmap.gov/v1/json` with `x` = longitude, `y` = latitude, `wkid=4326`, `units=Meters`, `includeDate=false`. No key. `value` read as a string or a number (§3.1), `reported` kept as text with unit `m`, `elevation_m` its double.
- **Why USGS, applying D132:** ASCE's documentation does not report the elevation it used (§3.2), and its about page says the tool takes elevation from the USGS National Map, which this service queries. If ASCE documents its `elevation` field (unit and meaning) under the license, the elevation can come from ASCE's reply instead, as a new adapter version, and the second call ends.
- **Measured** (2026-12-09, five calls at public landmarks): 0.5 s to 17.2 s, median 9.6 s. The deadline (§7.6) allows for it.

### 7.5 The stand-ins (`site/standin.py`) and D142's test site

Deterministic and offline, as the scripted engine is (D095); identity `standin` / `standin-1`, `test_values: true`, and every value plainly not real (round numbers). A table of rows keyed by exact coordinates, and a default row for every other point, so a developer can pick any spot on the map:

| Row | Coordinates | Snow | Elevation |
|---|---|---|---|
| **D142's test site:** the Vermont State House, Montpelier | 44.2622, −72.5809 | `found`, reported "50" psf | `found`, 150 m |
| Case study | 44.5438, −72.8143 (Mount Mansfield's summit) | `unsupported`, `case_study` | `found`, 1,000 m |
| Alaska | 61.2176, −149.8953 (Anchorage City Hall) | `unsupported`, `alaska_local_values` | `found`, 30 m |
| No value | 40.0, −30.0 (the open Atlantic) | `not_available`, `no_value` | `not_available`, `unrecognized_reply` |
| Service failure | 0.0, 0.0 | `not_available`, `service_failed` | `not_available`, `service_failed` |
| Any other point | — | `found`, reported "40" psf | `found`, 100 m |

The rows say nothing about those places: the values are test values, and the source says so ("Test values, not real data", D142). `ANL-001`'s hand calculations use the test site's 50 psf (2.3940129490167923 kPa).

### 7.6 Settings, deadlines, and development (item 8)

Read by a `SiteSettings.from_env` in `site`; `api` wires it into the application, as `AiSettings`:

| Variable | Values | Default |
|---|---|---|
| `HOMEDESIGN_SITE_SNOW` | `none`, `standin`, or `asce` | `none` |
| `HOMEDESIGN_SITE_ASCE_TOKEN` | the ASCE Hazard Tool API key | — (required for `asce`; never logged, held out of `repr`) |
| `HOMEDESIGN_SITE_ELEVATION` | `none`, `standin`, or `usgs` | `none` |
| `HOMEDESIGN_SITE_LOOKUPS_PER_HOUR` | a positive integer | 10 (proposal 3) |

- `none` means the lookup is unavailable: results are `not_available` / `not_configured`, no call is made, and nothing counts against the limit. `asce` without a token refuses to start, as the AI adapter without a key does.
- **Deadlines:** each provider has 20 s from the start of the lookup, and the two run in parallel, so a set takes at most about 20 s plus the store. The route runs the lookup in the thread pool, as proposals do.
- **Development:** `scripts/dev.sh` defaults both to `standin`. A developer may opt in to `usgs` (no key; coordinates go to USGS) or, once licensed, `asce` with the product owner's token, outside CI, as D103 allows for the AI.
- **CI and every test** use the stand-ins or the adapters over a fake HTTP transport with recorded replies (§14): no network, no token.

## 8. What analyses read

### 8.1 `SiteInputs`

`ProjectService.site_inputs(project_id) -> SiteInputs | None` is the only way an analysis reads the site. It returns `None` when no site is set, otherwise the stored `snow` and `elevation` results of §6.2 **without** `latitude`, `longitude`, or `set_at`. `SiteInputs` has no field that can hold a coordinate, and `site_inputs` reads the `lookup` column only. The `lookup` JSON is the same shape, so storing and reading cannot add a coordinate.

### 8.2 Fingerprint and staleness (item 9; vs-04.md item 15)

- `SiteInputs.fingerprint_fragment()` gives the canonical object an artifact adds to its fingerprint's external inputs (artifacts.md §2.3): `{"site": null}` with no site; otherwise each result's `status`, `reason`, value (`ground_snow_load_kpa`, `elevation_m`), `reported`, `standard`, `risk_category`, and `source`. Never `retrieved_at` or `set_at`, so a repeated lookup that returns the same values stales nothing, and never the coordinates.
- An artifact puts in its fingerprint exactly the fields of the fragment its builder reads (D061's exactness, item 15); `ANL-001` declares which. Setting, replacing, or deleting the site is then a change of external input: no revision, and only the artifacts that read it become `STALE`, as with the price book. Moving the site to another point with the same derived values stales nothing.
- In this task no artifact reads the site, so no fingerprint changes and every existing golden fingerprint stays as it is.

## 9. Privacy (item 10; D131)

The coordinates exist only in the request and response bodies of §6.1 and §6.2, the site table, and the requests to the two services. Specifically:

- **Not in the model or its records:** no snapshot, revision, operation (the site routes are not commands), artifact payload or fingerprint, preview, proposal record, or AI context (§10).
- **Not in logs:** one `INFO` line per set with project, each result's status, reason, and provider, whether a call was made, and duration; one per delete with project and whether a site existed; never coordinates, derived values (they narrow the region), URLs, reply bodies, or the token. A provider failure logs a `WARNING` with the exception's class only.
  - The `httpx` client logs every request's URL at `INFO`, which would include the coordinates and the token: the application sets the `httpx` and `httpcore` loggers to `WARNING`.
  - `httpx`'s exceptions quote the URL: adapters catch them and keep only the class, and never chain them (`raise … from None` where they re-raise). The unhandled-error log is already type and frames only (`_log_internal`).
- **Not in errors:** error bodies never quote a provider's message or reply. A 422 for a bad coordinate echoes the value to its sender only.
- **Not in `repr`:** `SitePoint` and the settings' token are excluded from `repr`, so an accidental log or assertion message shows neither.
- **Not in fixtures or documents,** except the stand-in's landmark and test coordinates (§7.5).

## 10. The AI (proposal 4, D146)

`build_context(head)` is a pure function of the snapshot (ai-proposals.md §3), and the site is not in the snapshot, so the AI already receives neither the coordinates nor the derived values. This task records it: ai-proposals.md §3's "Never in the context" gains "the project's site, its coordinates, and its looked-up values (D131)", and a test with sentinel coordinates and sentinel values shows none reaches the context, as the price book's test does (AI-001 §11 item 10). `ALT-001` makes D140's other AI changes.

## 11. The disclosure (item 11; D131, D132)

The browser shows it beside the map before a site is first set (`UI-006` sets the layout and the map and search providers' part). The server's part is the status route (§6.5), which names the services; the text, recorded in analysis.md, with the names filled in from it:

> **Your site stays private.** It is stored only with this project, never in the design, its history, or anything you share, and you can remove it. When you set it, its coordinates are sent once to the ASCE Hazard Tool, for the snow load, and to the USGS Elevation Point Query Service, for the elevation.

With the stand-ins: "Test values, not real data: the location is not sent anywhere." With a service set to `none`: that service's clause is left out, and the panel says the snow load (or elevation) is not available.

## 12. Documents, OpenAPI, and generated types (item 12)

- **`docs/architecture/analysis.md`** (new, vs-04.md item 16), started with "The site and the site lookup": §3's facts with their sources, the interfaces, statuses, adapters, stand-ins, settings, routes, errors, `SiteInputs` and its fragment, privacy, and the disclosure. `ANL-001` adds loads, checks, and methods.
- **interfaces.md:** §1 (a `site` bullet; `project` holds the site table), §5 (the four routes), §7 (`SITE_LOOKUP_LIMITED`, 429), §8 (the site is owner-only, replaceable, and deletable, and outside the audit trail), §10 (engineering load cases now begin in analysis.md).
- **ai-proposals.md** §3 (§10 here). **dependencies.md** §9 (the site log lines and what they omit). **artifacts.md** §2.3 (the site fragment as an external input, for `ANL-001`'s artifact).
- **OpenAPI:** models `SetSiteRequest`, `Site`, `SiteResponse` (`{site}`), `SiteLookupStatus`; each route's success and error responses; examples use the test site only. Regenerate `docs/architecture/schemas/openapi.v1.json` and the frontend's `src/api/schema.d.ts`; the drift checks enforce it.
- **Roadmap:** status, and the limitations (the ASCE adapter untried against the live API until the license; physical deletion follows hosting retention; the in-memory, per-process lookup limit).

## 13. Dependencies (item 13)

The adapters need an HTTP client. **`httpx`** is already installed at runtime (the `anthropic` SDK depends on it) and is a declared test dependency; this task declares it as a direct runtime dependency, pinned in `pyproject.toml` and `uv.lock`. *(Corrected at implementation, §18 item 1: the SDK depends on `httpx2`, which the AI adapter already uses; `httpx` is the test client's only. `httpx2` is the client declared and used, for the reasons given here.)* It gives timeouts, a replaceable transport for recorded replies, and the client the tests already use. The alternative, the standard library's `urllib`, adds nothing to install but has no transport to replay recordings through, so the tests would patch the network instead. No other dependency.

## 14. Acceptance criteria and automated tests

With the memory store and PostgreSQL (the same contract tests), the stand-ins, and the adapters over a fake `httpx` transport. No network and no token.

1. **Migration:** `0007_site` applies on a database at `0006`; the range checks hold; a row can be updated and deleted (no append-only trigger).
2. **Set and read (AC4-01):** setting the test site stores its coordinates and both results exactly as §6.2 shows (the stand-in's values and identities); reading returns them; replacing stores the new point and new results; `{"site": null}` before any set.
3. **No revision (AC4-06):** setting, replacing, and deleting create no revision, operation, artifact row, or head change, and leave every existing artifact's fingerprint unchanged.
4. **Delete:** 204 with and without a site; afterwards the read is null, `site_inputs` is `None`, and neither the coordinates nor the results remain in the store (PostgreSQL: no row; memory: no entry).
5. **Body (§6.1, §6.4):** each error row, at the bounds (±90, ±180 accepted; one past refused); `NaN` and `Infinity` refused by the strict parser; strings refused.
6. **Statuses (§7.3):** each stand-in row of §7.5 gives its statuses and reasons; `none` gives `not_configured` for both, with no call made.
7. **The ASCE adapter against replies written from ASCE's documentation** (`backend/tests/fixtures/site/asce/`, each file saying it is from the documentation, not recorded): a 7-22 reply with `riskCategory2` as a string and as a number; "Case Study" in a value; an Alaska reply (Notes "Case Study", and "See Details"); `riskCategory2` "0", missing, empty, negative, and not a number; `noSnowFeatures` true; a reply that is not JSON; HTTP 400, 401 (`{"code":401,"message":"Token required"}`), 429 with a plain-text body, 500, 502 then 200 (the retry), 503 HTML, a connection error, and a timeout. Each maps as proposal 2 and §7.2 say. The request sent has exactly `lat`, `lon`, `standardsVersion=7-22`, `riskLevel=2`, and `token`.
8. **The USGS adapter against recorded replies** (`backend/tests/fixtures/site/usgs/`, captured from the live service at the stand-in's landmark coordinates, which are public): `value` as a string and as a number, `"0.000000000"` (found, 0 m), the plain-text 200 body, 400, and a timeout.
9. **Conversion:** "50" psf gives 2.3940129490167923 kPa (the double nearest the exact quotient); the reported text is kept as sent.
10. **Repeats (proposal 1):** each row of proposal 1's table, with a counting fake provider.
11. **Limit (proposal 3):** the 11th lookup in an hour is 429 `SITE_LOOKUP_LIMITED` with `Retry-After` and stores nothing; reused results and `none` providers do not count; actors are counted separately; the window slides (injected clock).
12. **`SiteInputs` and the fragment (§8):** no field holds a coordinate (checked on the type and by sentinel coordinates absent from its canonical bytes); two sites at different points with the same results give the same fragment; changing any value, status, reason, or source changes it; `retrieved_at` does not.
13. **Nowhere else (AC4-01, D131):** with a site at sentinel coordinates (digits that occur nowhere else, such as 43.123457, −71.987654) set, replaced, and deleted around commits, previews, proposals, and every artifact read: the sentinels' text appears in no snapshot, revision, operation row, artifact row or payload, proposal record, AI context, or response other than the site routes', and in no log record at any level from any logger, the adapters' included (captured with the application's logging configuration); the token appears in no log record or error body.
14. **The AI (AC4-11):** the context built for a project with a site contains neither the sentinel coordinates nor the sentinel derived values.
15. **Authorization (D050):** another actor gets 404 on the three project routes and leaves the site unchanged.
16. **Status route (§6.5):** each configuration gives its row; it needs authentication.
17. **Start-up:** `asce` without a token refuses to start, and the message has no token; unset variables mean `none`.
18. **Import boundary:** nothing under `homedesign/site` imports `homedesign.project`, `homedesign.api`, `homedesign.dependencies`, or `homedesign.ai` (an `ast` test, as AI-001's).
19. **OpenAPI:** each new route's responses validate against the committed document; the document, `schema.d.ts`, and fixtures are current.
20. **Existing suites** pass unchanged (AC4-13).

The checks' use of the site (balanced and unbalanced snow, "Missing information", "Not checked", recorded derived values in payloads, stale exactly the readers) is `ANL-001`'s part of AC4-01 and AC4-06; the golden scenario's site and the matrix are `TEST-005`'s.

## 15. For the product owner (with the ASCE license, D132)

None blocks this task. When obtaining the license, ask ASCE:

- how a 7-22 site-specific case-study location in the contiguous United States is reported in the snow reply (the documentation describes it for 7-10, 7-16, and Alaska only);
- what the reply's `elevation` field is (unit, dataset, and whether it is the elevation the load was mapped for);
- the allowance and request rate, and whether results may be stored per customer project and shown to the customer (D132's open terms).

With the license, a developer records live replies at the stand-in's landmark coordinates and replaces the documentation-based fixtures; any difference in shape is a new adapter version and a reviewed diff.

## 16. Proposals for approval

**Your judgment** (one at a time, in this order). **All four decided as recommended (2026-12-09):** [D143](../../product/decisions/D143-vs04-site-lookup-failures-and-repeats.md)–[D146](../../product/decisions/D146-vs04-ai-context-without-the-site.md).

1. ~~**A lookup that fails, and setting the site again** (§6.1 step 2).~~ **Approved: [D143](../../product/decisions/D143-vs04-site-lookup-failures-and-repeats.md)** (2026-12-09), as recommended. D132 says "one lookup, when the site is set". It does not say what happens when that lookup fails or is not configured (today, without the license, the snow lookup is always `not_configured` in production), or when the owner sets the same point again.
   *Recommendation:* **store the site whatever the lookup gives, and repeat only what is missing.** A set always stores the site, with `not_available` results where the lookup failed. Setting it again repeats a result's lookup only if the point changed or that result is `not_available`; otherwise it reuses the stored result (no call, nothing counted, `looked_up` empty). So "Try again" in the browser is the same set, a license obtained later fills in sites set before it, and a found load is never fetched twice for one point. No retry route, and no background retries.

   | Stored result for this point | Set again with the same point | Set with another point |
   |---|---|---|
   | `found` or `unsupported` | reused | looked up |
   | `not_available` (any reason) | looked up | looked up |

   *Alternatives:* (a) **refuse to store a site unless the snow lookup succeeds** (503): the site and its load always come together, but no site can be set until the license exists, and a service outage blocks the owner; (b) **a separate "look up again" route**: explicit, but one more route and state for what a repeated set already does; (c) **retry in the background** until the services answer: no user action, but it needs a worker (none exists, open question 8) and keeps the coordinates queued.

2. ~~**Reading the snow reply** (§7.2, §7.3).~~ **Approved: [D144](../../product/decisions/D144-vs04-reading-the-snow-reply.md)** (2026-12-09), as recommended. ASCE documents `riskCategoryXX` for 7-22 as the ground snow load, but documents "Case Study" only for 7-10, 7-16, and Alaska, where a case-study load "will be given as '0' (which should be understood as 'N/A')"; how the contiguous United States reports a case study under 7-22 is not documented (§3).
   *Recommendation:* **only a positive number is a load; anything else is not one.**
   - `found` only when `riskCategory2` is a finite number greater than 0 (as text or a number).
   - `unsupported` / `case_study` when "Case Study" (case-insensitive) is any snow value or note; checks say "Not checked" (D132).
   - **Alaska** sites (`snow.alaska` or `attributes` present) are `unsupported` / `alaska_local_values`: ASCE's notes there require local adjustments ("increased by 15% for every 100 ft above the cited elevation" in some places) that the product does not apply. Vermont, the first target, is unaffected.
   - `not_available` / `no_value` for 0, a missing, empty, or negative value, or `noSnowFeatures` true: a 0 may mean "N/A", and unknown is never 0 (D075). A site whose real load is 0 (where it does not snow) then reads "Missing information" for snow, never a 0 the product cannot vouch for.
   - `not_available` / `unrecognized_reply` for any other shape.
   *Alternatives:* (a) **take 0 as 0 outside Alaska**: snowless sites get checked with no snow, but a case-study site that the contiguous-US reply reports as "0" would be checked as snowless, the unconservative error; (b) **support Alaska** with its documented `Value2` and the 15%-per-100-ft rule: more coverage, but it needs the site's elevation against a cited elevation per town, which is a method of its own; (c) **wait for ASCE to document 7-22 case studies** before building the adapter: certain, but the adapter would sit unbuilt until the license.

3. ~~**A limit on lookups** (§6.1 step 3).~~ **Approved: [D145](../../product/decisions/D145-vs04-site-lookup-limit.md)** (2026-12-09), as recommended. Each lookup spends the license's monthly allowance (ASCE's sample shows "69/1000"), which all users share, and a set can take up to 20 s; nothing stops an owner from moving the pin a hundred times.
   *Recommendation:* **10 lookups per actor per hour,** counting a set that makes at least one external call (reused results and `none` providers do not count, as D104 counts only requests that reach the engine); the 11th is 429 `SITE_LOOKUP_LIMITED` with `Retry-After`, and **nothing is stored**, so the previous site stays. An in-memory sliding window per process, as the AI's limiter (D104's limitation applies); configurable by `HOMEDESIGN_SITE_LOOKUPS_PER_HOUR`.
   *Alternatives:* (a) **no limit,** relying on reuse (proposal 1): simplest, but one owner can spend the shared allowance; (b) **store the site with `not_available` / `limited`** instead of refusing: the pin moves, but the site then has no load until set again; (c) **a project-wide monthly cap** matched to the license: closer to cost, but unknown until the license is priced.

4. ~~**Whether the AI's context says a site is set** (§10).~~ **Approved: [D146](../../product/decisions/D146-vs04-ai-context-without-the-site.md)** (2026-12-09), as recommended. D131: "The AI receives neither the coordinates nor the derived site values, only whether a site is set." AC4-11: "The AI receives no … site value."
   *Recommendation:* **nothing about the site in the context;** `ai-context-1` stays as it is. Read D131's "only whether a site is set" as the most the AI may receive, not something it must. No current use needs it: the AI never reports check results (D140), and whether a site is set changes no command it can propose. Adding it would change the context format, its golden file, and `build_context`'s input (today a snapshot only).
   *Alternative:* **add `site_set: true | false`** to the context in a new format `ai-context-2`, so the AI can tell the user to set a site when asked about snow; `build_context` then takes the flag beside the snapshot.

**Routine** (they follow from D026, D029, D050, D056, D061, D095, D103, D111, D131, D132, D142, vs-04.md items 13, 15, and 16, and the price book's, AI-001's, and API-002's patterns; they can be approved together). **All nine approved together (2026-12-09).**

5. **The `site` module** (§1, §7.1, §14 item 18): providers, adapters, stand-ins, lookup, settings, and limit in a new `site` module that imports nothing from `project`, `api`, `dependencies`, or `ai`; `project` holds the table and service.
6. **Storage** (§5): `0007_site.sql` with one replaceable, deletable row per project (coordinates, `set_by`, `set_at`, the `lookup` JSON); store methods in both stores; vs-04.md §18's "migration `0007`" read as VS-04's migrations from `0007`, one file per task; the limitation on physical deletion recorded.
7. **Routes and errors** (§6): `PUT`, `GET`, `DELETE …/site` and `GET /api/v1/site-lookup`; the strict body with range checks; 200, 200, 204; the order with the lookup outside the transaction; `SITE_LOOKUP_LIMITED`; provider failures stored, never 503.
8. **Providers and settings** (§3.2, §7.2, §7.4–§7.6): requests fixed at ASCE 7-22 and Risk Category II; the ASCE adapter per the OpenAPI document and the sample reply; elevation from USGS by D132's rule, since ASCE's reply does not document one; the stand-ins with D142's test site at the Vermont State House and the other test rows; four settings, `none` by default; 20 s deadlines in parallel; `dev.sh` defaults to the stand-ins; CI on stand-ins and recorded or documentation-based replies.
9. **What analyses read** (§8): `SiteInputs` without coordinates as the only reader; values in SI with the reported text kept; the fingerprint fragment without timestamps or coordinates; staleness through external inputs, declared by `ANL-001`.
10. **Privacy** (§9): coordinates only in the site routes, the table, and the two requests; content-free log lines; `httpx` loggers at `WARNING`; no exception text or URLs; no `repr`; the sentinel test.
11. **Disclosure** (§6.5, §11): the status route names the services; the text above, recorded in analysis.md; `UI-006` places it with the map's.
12. **Documents** (§12): analysis.md started with the site; interfaces.md, ai-proposals.md, dependencies.md, artifacts.md; OpenAPI and generated types regenerated; the roadmap.
13. **Dependency** (§13): `httpx`, already installed, declared and pinned as a runtime dependency, with the tradeoff against `urllib` stated.

The judgment items are recorded as [D143](../../product/decisions/D143-vs04-site-lookup-failures-and-repeats.md)–[D146](../../product/decisions/D146-vs04-ai-context-without-the-site.md); D132 is refined by D143 (repeats) and D144 (case-study and zero values), and D131 by D146 (the AI's context). The routine items need no decision record; the implementation records their contracts in analysis.md and the documents of §12.

## 17. Definition of done

- All §14 tests pass; `scripts/check.sh` and CI pass, with no token and no network in CI.
- analysis.md (the site), interfaces.md, ai-proposals.md, dependencies.md, and artifacts.md describe what was built; the OpenAPI document and generated types are current; the roadmap's status and limitations are updated.
- The USGS fixtures are recorded; the ASCE fixtures say they come from the documentation, until the license allows recording (§15).
- Changed files, tests, limitations, and next steps are summarized (AGENTS.md).

## 18. Implementation notes (2026-12-09)

Implemented as agreed. No new decision was needed; these notes record where the implementation had to choose or found a fact the draft did not have.

1. **The HTTP client is `httpx2`, not `httpx` (§13).** `anthropic` 2.17.0 depends on `httpx2` 2.18.0 (with `httpcore2`), and the AI adapter already imports it; `httpx` 0.28 is installed only as the test client's dependency. §13's reasons (already installed at runtime, timeouts, a replaceable transport) describe `httpx2`, so it is declared and pinned (`httpx2==2.18.0`): nothing new is installed. The loggers set to `WARNING` are `httpx2` and `httpcore2` (which the adapters use) and `httpx` and `httpcore` (§9 names them; the test client's).
2. **`looked_up`** lists the results the request obtained anew rather than reused, so a `none` provider's fresh `not_configured` is listed though no call was made; whether a call was made is the log line's `called`.
3. **Stand-ins count against the limit,** as the services they stand in for (D145 counts "a set that makes at least one external call"); otherwise development and the tests could not show the limit. `none` providers do not count.
4. **The set route answers `{site, looked_up}`** with the same `site` object as the read route, as a model of its own, `SetSiteResponse`, beside §12's `SetSiteRequest`, `Site`, `SiteResponse`, and `SiteLookupStatus`. Snow and elevation results are `SiteSnow` and `SiteElevation`.
5. **ASCE reading details (D144):** "Case Study" is tested before Alaska, so an Alaska reply whose Notes say "Case Study" is `case_study`, and any other Alaska reply is `alaska_local_values`. Where Alaska's `attributes` sit in the reply is undocumented; the adapter treats an `alaska` field or result that is set, or `attributes` anywhere under `snow`, as Alaska. Text that is not a number (`"N/A"`, `"NaN"`) is `unrecognized_reply`; null is `no_value`. 401 and 403 log a warning to check the token.
6. **Retries:** one retry for a connection error or 502–504 when at least 1 s is left before the deadline; none after a timeout (it used the time). USGS gets the same policy.
7. **Conversion** is done with `Fraction` rather than `Decimal`: a decimal quotient by 0.09290304 does not terminate, so only an exact fraction is "rounded once". "50" gives 2.3940129490167923, as the draft said.
8. **`site_inputs` reads the `lookup` column only,** through a store method of its own (`get_site_lookup`).
9. **USGS recordings (2026-12-09)** at the stand-in rows' public landmarks: the State House's elevation is now 163.48 m (165.69 m when drafted, probably a dataset update), Mount Mansfield 1,337.6 m, Anchorage City Hall 33.3 m; the open Atlantic and (0, 0) answer HTTP 200 with plain text; a missing parameter answers 400 with `{"errorMessage": …}`. Times were 0.3–15.5 s. The `"0.000000000"` fixture is the State House recording with the value edited, and says so; no landmark in coastal water is a stand-in row.
10. **Tests** (`backend/tests/test_site.py`, 122 on both stores) cover §14's items 1–19; a disabled logger setting makes the sentinel test fail on the HTTP client's request lines, which carry the coordinates and the token. The shared API test client now accepts 204 responses.
