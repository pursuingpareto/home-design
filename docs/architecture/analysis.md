# Analysis (analysis v1)

**Status:** v1, 2026-12-09. Started by [SITE-001](../implementation/tasks/SITE-001.md) with §2, the private site and its one site-load lookup, as vs-04.md item 16 asks. `ANL-001` adds the loads, the member checks, their methods, and the result wording (D133, D134).  
**Code:** `backend/src/homedesign/site/` (providers, adapters, stand-ins, lookup, limit, settings, `SiteInputs`); the table, store methods, and site service in `backend/src/homedesign/project/` (migration `0007_site.sql`, `service.py`); the routes in `api/routes.py`. **Decisions:** [D131](../product/decisions/D131-vs04-private-site.md), [D132](../product/decisions/D132-vs04-site-loads-and-design-value-sources.md), [D142](../product/decisions/D142-vs04-inputs-for-reference-house-and-tests.md), [D143](../product/decisions/D143-vs04-site-lookup-failures-and-repeats.md)–[D146](../product/decisions/D146-vs04-ai-context-without-the-site.md).

Every result here is preliminary analysis, never a professionally verified design (AGENTS.md principle 6).

## 1. Scope

VS-04 estimates gravity loads from the site and checks members for a layperson user, who specifies no loads ([D129](../product/decisions/D129-vs04-system-estimated-loads-and-member-strength.md)), under ASCE 7-22 and NDS 2024 ([D130](../product/decisions/D130-vs04-design-standards.md)). This version specifies what the analyses read from the site; the loads and checks come with `ANL-001`.

## 2. The site and the site lookup

A project has at most one **private site**: the house's latitude and longitude, stored with the project outside the model and owner-only (D131). Setting it **looks up once** ASCE 7-22's ground snow load for the site and the site's elevation (D132). Analyses read only the **derived values** (§2.7), never the coordinates.

### 2.1 What the services take and return (read 2026-12-09)

- **ASCE Hazard Tool API** ([OpenAPI document](https://api-hazard.asce.org/docs/assets/openapi.yml), version 1.0.0): `GET https://api-hazard.asce.org/v1/snow` with `lat`, `lon`, `standardsVersion` (`7-10`, `7-16`, `7-22`), `riskLevel` (1–4), and the key in the query parameter `token`. Errors are JSON `{code, message, requestId?}`: 400 bad parameters, 401 token missing or not recognized (a live probe without a token returned `{"code":401,"message":"Token required"}`), 404 bad path, 429 the monthly allowance or the request rate exceeded (plain text, `Retry-After`), 500/502/503/504 server or upstream failures (502–504 retried with backoff; bodies may be HTML). The monthly quota counts successful requests and resets on the 1st. The OpenAPI document does not describe the snow reply's body.
- **ASCE's API page** ([asce.org](https://www.asce.org/publications-and-news/asce-hazard-tool/api)): a key from the Hazard Tool Account Manager for every request; a monthly maintenance window (the last Tuesday, 5–9 AM Eastern); coverage of the contiguous United States, Alaska, Hawaii, Puerto Rico, Guam, American Samoa, and the U.S. Virgin Islands. Its sample snow reply has `requestInfo` (with `url`, which echoes the request, the token included, and `currentMonthlyRequestNumber`, "69/1000") and `snow` with `noSnowFeatures`, `isNewHampshire_7_16`, `state`, and `snowResults`, an array of `{key, value}` (`mri20yr`, `elevation`, `winterWind`, `alaska`, `riskCategoryN`); values are strings or numbers. Its error list (500 for a bad key or an exceeded limit) disagrees with the OpenAPI document; the adapter follows the OpenAPI document.
- **"Hazard Tool API Documentation"** (PDF, 2025-02-04): for 7-22, `riskCategoryXX` is the ground snow load in lb/ft² for the risk category requested. For 7-22 in Alaska, `attributes.Value1`–`Value4` and `attributes.Notes`; "Case Study" means a site-specific study is required and the load is given as "0", to be read as "N/A"; "See Details" warns of local statutory values and, in some places, an increase of 15% per 100 ft above the cited elevation. "Case Study" in `Display_1` is documented for 7-10 and 7-16 only. No elevation field is documented.
- **ASCE's terms** ([asce.org](https://www.asce.org/publications-and-news/asce-hazard-tool/terms)): "as is"; users should confirm output with the local authority having jurisdiction. Nothing on API use or storing results (D132's license questions stay the product owner's, SITE-001 §15). The tool "incorporates elevation data from the USGS National Map" ([about](https://www.asce.org/publications-and-news/asce-hazard-tool/about)).
- **USGS Elevation Point Query Service** ([docs](https://epqs.nationalmap.gov/v1/docs), OpenAPI 3.0.1, version 1.0.0): `GET https://epqs.nationalmap.gov/v1/json?x=<lon>&y=<lat>&wkid=4326&units=Meters&includeDate=false`, no key. The reply is `{location, locationId, value, rasterId, resolution}`; `value` is a **string** in meters (a number in feet). A point in the open Atlantic answers HTTP 200 with a plain-text error body under a JSON content type; a missing parameter answers 400 with `{"errorMessage": …}`. Measured at public landmarks: 0.3 s to 17.2 s.

### 2.2 The request

- **Fixed:** `standardsVersion=7-22` (D130) and `riskLevel=2`. A single-family house is ASCE 7-22 Risk Category II (Table 1.5-1), and in 7-22 the ground snow load depends on the risk category, so the one value read is `riskCategory2`. A change of edition or category is a new adapter version.
- **The token travels in the URL,** and ASCE's reply echoes the URL. Neither the URL nor the raw reply is logged or stored (§2.8).
- **Elevation comes from USGS** by D132's rule ("from the same reply if it reports the elevation it used, otherwise from USGS's public elevation query"): ASCE's documented reply has no elevation, and the sample's undocumented `elevation` ("1045.11") states neither unit nor meaning. If ASCE documents it under the license, a new adapter version can read it and the second call ends.

### 2.3 Interfaces (`site/providers.py`)

```python
@dataclass(frozen=True)
class SitePoint:                     # the only type that holds coordinates; repr shows neither
    latitude: float
    longitude: float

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

- Only the adapters know a service (AGENTS.md principle 5); the rest of `site`, `project`, and the analyses see these types only. `site` imports nothing from `project`, `api`, `dependencies`, or `ai`.
- `deadline` is an absolute `time.monotonic` time. Providers never raise for a service failure: every connection error, timeout, HTTP status other than 200, and unreadable reply becomes `not_available` with a reason, and a result never holds an exception's text, a URL, or a reply body. The lookup also turns anything a provider raises into `not_available` / `service_failed`.

### 2.4 Results and statuses

A **snow result** is `{status, reason, standard: "ASCE/SEI 7-22", risk_category: 2, ground_snow_load_kpa, reported, source, retrieved_at}`; an **elevation result** is `{status, reason, elevation_m, reported, source, retrieved_at}`. `reported` is `{value, unit}`: the value exactly as the service gave it, as text (`psf` or `m`), kept for the detailed view; `source` is the provider's identity. A value and `reported` are present exactly when the status is `found`.

| `snow.status` | When | `reason` | What `ANL-001` says (D132, D134) |
|---|---|---|---|
| `found` | `riskCategory2` is a finite number greater than 0, as text or a number | null | uses it |
| `unsupported` | "Case Study" (any letter case) in any snow value or note; an Alaska reply | `case_study`, `alaska_local_values` | "Not checked": the site needs a site-specific snow study (or Alaska's local values) |
| `not_available` | no provider configured; the service failed; 429 from the service; 0, missing, empty, negative, or `noSnowFeatures` true; any other shape | `not_configured`, `service_failed`, `limit_at_service`, `no_value`, `unrecognized_reply` | "Missing information": the site's snow load |

- **Only a positive number is a load** ([D144](../product/decisions/D144-vs04-reading-the-snow-reply.md)): a 0 may mean "N/A", and unknown is never 0 (D075). Case study is tested before Alaska, so an Alaska reply whose Notes say "Case Study" is `case_study`; any other Alaska reply (`alaska` set, as a field or a result, or `attributes` anywhere in `snow`) is `alaska_local_values`. Text that is not a number (`"N/A"`, `"NaN"`) is `unrecognized_reply`.
- **Conversion:** `ground_snow_load_kpa` is the reported psf times 4.4482216152605 N / 0.09290304 m² / 1000, computed exactly (as a fraction) and rounded once to the nearest double: "50" gives 2.3940129490167923.
- `elevation.status` is `found` (a finite number, which may be 0 or negative) or `not_available` with the same reasons except `limit_at_service`. A body that is not the documented JSON, like USGS's plain-text 200, is `unrecognized_reply`. An elevation that is not available does not stop the snow load from being used: the elevation is shown and recorded, not used in D133's loads.

### 2.5 Adapters and stand-ins

- **ASCE** (`site/adapters/asce.py`, `asce-hazard-tool` / `asce-7-22-rc2-1`): `lat` and `lon` as the doubles' shortest round-trip text, `standardsVersion=7-22`, `riskLevel=2`, `token`. Only `riskCategory2` and the Alaska and case-study markers are read; the rest, `requestInfo` included, is discarded unread. 401 and 403 log a warning to check `HOMEDESIGN_SITE_ASCE_TOKEN`. **Untried against the live API until the license** (SITE-001 §15): its tests replay replies written from ASCE's documentation (`backend/tests/fixtures/site/asce/`, each saying so). With the license, recordings at the stand-ins' landmark coordinates replace them, and any difference in shape is a new adapter version.
- **USGS** (`site/adapters/usgs.py`, `usgs-epqs` / `usgs-epqs-1`): `x` = longitude, `y` = latitude, `wkid=4326`, `units=Meters`, `includeDate=false`. `value` is read as a string or a number; `elevation_m` is its double. Its tests replay replies recorded from the live service at the stand-ins' public landmarks (`backend/tests/fixtures/site/usgs/`).
- **HTTP** (`site/adapters/_http.py`, over `httpx2`): each attempt gets the time left before the deadline; one retry for a connection error or HTTP 502–504 when at least 1 s is left; none after a timeout, for 429, or for any other status.
- **Stand-ins** (`site/standin.py`, `standin` / `standin-1`, `test_values: true`): deterministic and offline, with round values that are plainly not real. Rows are keyed by exact coordinates; every other point gets the default row. The rows say nothing about those places ("Test values, not real data", D142).

| Row | Coordinates | Snow | Elevation |
|---|---|---|---|
| D142's test site: the Vermont State House, Montpelier | 44.2622, −72.5809 | `found`, "50" psf (2.3940129490167923 kPa) | `found`, 150 m |
| Case study | 44.5438, −72.8143 (Mount Mansfield's summit) | `unsupported`, `case_study` | `found`, 1,000 m |
| Alaska | 61.2176, −149.8953 (Anchorage City Hall) | `unsupported`, `alaska_local_values` | `found`, 30 m |
| No value | 40.0, −30.0 (the open Atlantic) | `not_available`, `no_value` | `not_available`, `unrecognized_reply` |
| Service failure | 0.0, 0.0 | `not_available`, `service_failed` | `not_available`, `service_failed` |
| Any other point | — | `found`, "40" psf | `found`, 100 m |

### 2.6 Settings, deadlines, the limit, and development

`SiteSettings.from_env` (in `site`) reads; `api` wires it into the application, and an invalid configuration refuses to start:

| Variable | Values | Default |
|---|---|---|
| `HOMEDESIGN_SITE_SNOW` | `none`, `standin`, or `asce` | `none` |
| `HOMEDESIGN_SITE_ASCE_TOKEN` | the ASCE Hazard Tool API key; never logged, held out of `repr` | — (required for `asce`) |
| `HOMEDESIGN_SITE_ELEVATION` | `none`, `standin`, or `usgs` | `none` |
| `HOMEDESIGN_SITE_LOOKUPS_PER_HOUR` | a positive integer | 10 |

- **`none`:** results are `not_available` / `not_configured`, no call is made, and nothing counts against the limit. Without the license, production snow lookups are `not_configured`.
- **Deadlines:** each provider has 20 s from the start of the lookup, and the two run in parallel, so a set takes at most about 20 s plus the store. The route runs the service in the thread pool.
- **The limit** ([D145](../product/decisions/D145-vs04-site-lookup-limit.md)): 10 lookups per actor per hour, counting a set that asks at least one configured provider (a stand-in counts, as the service it stands in for; reused results and `none` providers do not). Over the limit, 429 `SITE_LOOKUP_LIMITED` with `Retry-After`, and nothing is stored. An in-memory sliding window per process, reset on restart, as the AI's limiter (D104's limitation); a shared limiter waits for hosting (open question 8).
- **Development:** `scripts/dev.sh` defaults both services to `standin`. A developer may opt in to `usgs` (no key; the coordinates go to USGS) or, once licensed, `asce` with the product owner's token, outside CI, as D103 allows for the AI. CI and every test use the stand-ins or the adapters over a fake transport: no network and no token.

### 2.7 Routes, storage, and what analyses read

All under `/api/v1`, authenticated, owner-only (D050: another actor gets 404). Bodies are parsed strictly (API-001 §5).

| Route | Body | Success |
|---|---|---|
| `PUT /projects/{id}/site` | `{latitude, longitude}`: both required JSON numbers, no other keys, latitude in [−90, 90], longitude in [−180, 180]; stored as sent | 200 `{site, looked_up}` |
| `GET /projects/{id}/site` | — | 200 `{site: {...} \| null}` |
| `DELETE /projects/{id}/site` | — | 204, with or without a site |
| `GET /site-lookup` | — | 200, the status below |

A **site** is `{latitude, longitude, set_at, snow, elevation}` (§2.4). The coordinates leave the server only in the set and read routes' responses, to the owner. `looked_up` lists the results this request obtained anew rather than reused (`[]` when both were reused).

**Set, in order:** authenticate and authorize (401, 404); parse (415, 422); read the stored site without a lock; decide per result whether to look it up again ([D143](../product/decisions/D143-vs04-site-lookup-failures-and-repeats.md): a `found` or `unsupported` result for the same point is reused; a `not_available` one, or any result for another point, is looked up); check the limit if a configured provider will be asked; look up, outside any transaction; store in one transaction with the project row locked, replacing the row. The last request to store wins, also against a concurrent delete. A set always stores the site, whatever the lookup gives; there is no retry route and no background retry ("Try again" is the same set).

| Situation | HTTP | Code | Detail |
|---|---|---|---|
| Missing key, unknown key, not a number | 422 | `VALIDATION_FAILED` | `MISSING_FIELD`, `UNKNOWN_FIELD`, or `WRONG_TYPE` at the key |
| Latitude or longitude out of range | 422 | `VALIDATION_FAILED` | `OUT_OF_RANGE` at the key, `value` as sent |
| The lookup limit is reached | 429, `Retry-After` | `SITE_LOOKUP_LIMITED` | none; nothing stored |
| Unknown project, or another owner's | 404 | `NOT_FOUND` | none |

A provider failure is never an error of these routes, so they never return 503.

**Status** (`GET /api/v1/site-lookup`, as `GET /api/v1/ai`, D111): `{snow: {available, provider, provider_name, standard, risk_category, test_values}, elevation: {available, provider, provider_name, test_values}, lookups_per_hour}`. `provider_name` is "ASCE Hazard Tool", "USGS Elevation Point Query Service", or "Test stand-in"; for `none`, `available` is false and `provider` and `provider_name` are null. Nothing about the token.

**Storage** (migration `0007_site`): one row per project in `sites` (`project_id` primary key and foreign key, `latitude` and `longitude` as `double precision` with range checks, `set_by`, `set_at`, and `lookup`, the `{snow, elevation}` results as JSON without coordinates). Replaceable and deletable: no append-only trigger, no history, no tombstone. Setting, replacing, or deleting creates no revision, operation, or artifact row, and changes no head (D131). Migrations are one file per VS-04 task from `0007` (vs-04.md §18's "migration `0007`" read as VS-04's migrations): this one, then `EST-002`, `ENV-001`, and `ALT-001`.

**What analyses read:** `ProjectService.site_inputs(project_id) -> SiteInputs | None` is the only way an analysis reads the site. It reads the `lookup` column only and returns `None` with no site, otherwise the stored `snow` and `elevation` results. `SiteInputs` has no field that can hold a coordinate.

**Fingerprint:** `SiteInputs.fingerprint_fragment()` is the external input an artifact that reads the site adds to its fingerprint ([artifacts.md](artifacts.md) §2.3): `{"site": null}` with no site, otherwise each result's `status`, `reason`, value, `reported`, `standard` and `risk_category` (snow), and `source`. Never `retrieved_at` or `set_at`, so a repeated lookup with the same values stales nothing; never the coordinates, so moving the site to a point with the same results stales nothing. An artifact includes exactly the fields its builder reads (D061); `ANL-001` declares which. In VS-04's first task no artifact reads the site, so no fingerprint changed.

### 2.8 Privacy (D131)

The coordinates exist only in the set and read routes' bodies, the `sites` table, and the requests to the two services.

- **Not in the model or its records:** no snapshot, revision, operation (the site routes are not commands), artifact payload or fingerprint, preview, proposal record, or AI context (§2.9).
- **Not in logs:** one `INFO` line per set (`homedesign.project`) with project, each result's status, reason, and provider, whether a provider was called, which results were looked up, and duration; one per delete with project and whether a site existed; one per refused lookup. A provider failure logs a `WARNING` (`homedesign.site`) with the exception's class or the HTTP status only. Never coordinates, looked-up values (they narrow the region), URLs, reply bodies, or the token. The HTTP clients log every request's URL at `INFO`, so the application sets the `httpx2`, `httpcore2`, `httpx`, and `httpcore` loggers to `WARNING`. `httpx2`'s exceptions quote the URL: the adapters keep only the class and never chain or re-raise them; the unhandled-error log is type and frames only.
- **Not in errors:** error bodies never quote a provider's message or reply. A 422 for a bad coordinate echoes the value to its sender only.
- **Not in `repr`:** `SitePoint`, the stored row's coordinates, the settings' token, and the adapters show none of them.
- **Not in fixtures or documents,** except the stand-ins' landmark and test coordinates.
- **Deletion** removes the row and nothing in the application keeps a copy. PostgreSQL keeps a deleted row's bytes until vacuum, and the write-ahead log and backups keep them under the hosting's retention (open question 8).

### 2.9 The AI ([D146](../product/decisions/D146-vs04-ai-context-without-the-site.md))

`build_context(head)` is a pure function of the snapshot ([ai-proposals.md](ai-proposals.md) §3), and the site is not in the snapshot, so the AI receives neither the coordinates nor the derived values, and not whether a site is set; `ai-context-1` is unchanged.

### 2.10 The disclosure (D131, D132)

The browser shows it beside the map before a site is first set (`UI-006` places it with the map and place-search providers' part), naming the services from the status route:

> **Your site stays private.** It is stored only with this project, never in the design, its history, or anything you share, and you can remove it. When you set it, its coordinates are sent once to the ASCE Hazard Tool, for the snow load, and to the USGS Elevation Point Query Service, for the elevation.

With the stand-ins: "Test values, not real data: the location is not sent anywhere." With a service set to `none`, that service's clause is left out, and the panel says the snow load (or elevation) is not available.

### 2.11 Limitations

- The ASCE adapter is untried against the live API until the product owner holds the license; how 7-22 reports a contiguous-US case study, and what the sample's `elevation` field is, are questions for ASCE (SITE-001 §15).
- The lookup limit is in memory and per process (D145).
- Physical deletion follows the database's vacuum and the hosting's retention (§2.8).
- Wind, seismic, and every hazard besides ground snow are out of scope (D133), as are the 20-year value and the winter wind parameter, which the adapter drops.
