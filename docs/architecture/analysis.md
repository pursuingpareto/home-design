# Analysis (analysis v2)

**Status:** v2, 2026-12-09. Started by [SITE-001](../implementation/tasks/SITE-001.md) with §2, the private site and its one site-load lookup, as vs-04.md item 16 asks. [ANL-001](../implementation/tasks/ANL-001.md) adds §3–§8: the loads, the member checks, their methods, the tables, the result wording, and the `structural_checks` artifact (D133, D134, D147–D155).  
**Code:** `backend/src/homedesign/site/` (providers, adapters, stand-ins, lookup, limit, settings, `SiteInputs`); the table, store methods, and site service in `backend/src/homedesign/project/` (migration `0007_site.sql`, `service.py`); the routes in `api/routes.py`; `backend/src/homedesign/analysis/` (selector, load model, ASCE 7-22 loads, NDS 2024 checks, tables in `analysis/data/`, settings, the derivation). **Decisions:** [D131](../product/decisions/D131-vs04-private-site.md), [D132](../product/decisions/D132-vs04-site-loads-and-design-value-sources.md), [D133](../product/decisions/D133-vs04-load-and-member-scope.md), [D134](../product/decisions/D134-vs04-result-wording-and-detail-levels.md), [D142](../product/decisions/D142-vs04-inputs-for-reference-house-and-tests.md), [D143](../product/decisions/D143-vs04-site-lookup-failures-and-repeats.md)–[D146](../product/decisions/D146-vs04-ai-context-without-the-site.md), [D147](../product/decisions/D147-vs04-allowable-stress-design.md)–[D155](../product/decisions/D155-vs04-confirming-asce-7-22-values.md).

Every result here is preliminary analysis, never a professionally verified design (AGENTS.md principle 6).

## 1. Scope

VS-04 estimates gravity loads from the site and checks members for a layperson user, who specifies no loads ([D129](../product/decisions/D129-vs04-system-estimated-loads-and-member-strength.md)), under ASCE 7-22 and NDS 2024 ([D130](../product/decisions/D130-vs04-design-standards.md)). §2 specifies the site and what the analyses read from it; §3–§8 the gravity loads, the member checks of the timber frame, the tables, the results, and the `structural_checks` artifact. Out of scope: wind, seismic, uplift, lateral design, connections, bearing, sills, knee braces, foundations, and snow drifts beyond the gable's unbalanced load (D133; §6.3).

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

**Fingerprint:** `SiteInputs.fingerprint_fragment()` is the external input an artifact that reads the site adds to its fingerprint ([artifacts.md](artifacts.md) §2.3): `{"site": null}` with no site, otherwise each result's `status`, `reason`, value, `reported`, `standard` and `risk_category` (snow), and `source`. Never `retrieved_at` or `set_at`, so a repeated lookup with the same values stales nothing; never the coordinates, so moving the site to a point with the same results stales nothing. An artifact includes exactly the fields its builder reads (D061). `structural_checks` reads every field, and adds a found snow load's UTC day (§7.3, [D153](../product/decisions/D153-vs04-snow-lookup-date-in-checks.md)); it is the only artifact that reads the site.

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

The browser adds a second paragraph for the map and the place search (`UI-006` §5.3; [D173](../product/decisions/D173-vs04-map-and-place-search-providers.md)), naming the providers from its build-time configuration:

> **The map** is shown by {the tile provider}, which sees the areas you view. **The search** sends what you type to {the search provider}. Neither receives the pin's position from this product.

With the map or the search off (the default without configuration), its sentence is left out. The dialog opens on the disclosure, and no tile is requested until the owner presses **Show the map**.

### 2.11 Limitations

- The ASCE adapter is untried against the live API until the product owner holds the license; how 7-22 reports a contiguous-US case study, and what the sample's `elevation` field is, are questions for ASCE (SITE-001 §15).
- The lookup limit is in memory and per process (D145).
- Physical deletion follows the database's vacuum and the hosting's retention (§2.8).
- Wind, seismic, and every hazard besides ground snow are out of scope (D133), as are the 20-year value and the winter wind parameter, which the adapter drops.

## 3. Loads (ASCE 7-22, allowable stress design)

Every value in this section that comes from ASCE 7-22 or IBC 2024 is taken from a cited **secondary source**: the standards' text was not available (ANL-001 §3.1, read 2026-12-09: ICC's "Demystifying Loads … 2024 IBC and ASCE 7-22" deck; STRUCTURE, 2025-11-03; MiTek, 2025-06-16; Nucor, 2026-01; Tekla Structural Designer 2026's "ASCE 7-22 updates"). Each must be confirmed against the standard before the real design-value table gets rows ([D155](../product/decisions/D155-vs04-confirming-asce-7-22-values.md)); a value that differs is a new method version. NDS 2024 Chapters 2–4 were read directly (AWC's free view-only chapters).

### 3.1 The load model (ANL-001 §6)

- **Simple spans between reference axes** (D058), using the axis length: longer than NDS 3.2.1's span, so conservative.
- **Knee braces carry no gravity load:** beams span post to post; a brace's weight goes to the post its lower end meets.
- **Loads travel by the frame's geometry,** not the connection graph: a joist bears on the beams at its ends, a purlin on the rafters at its ends, a beam end on the post whose top it meets, a rafter's foot on the post below it, a Level 1 post on the Level 0 post below. Level 0 posts bear on the sills (not checked).
- **The rafter pair is a three-hinged arch tied by the eave Y beams** (no ridge beam; [D149](../product/decisions/D149-vs04-rafter-thrust-checked.md)): each rafter bends as a simple inclined beam under its own loads; the thrust H = (V_A·R − Σ south loads' moments about the peak) / h, with V_A from the whole pair's equilibrium, so unbalanced loads are exact; the axial force at a foot is H cos θ + V sin θ; the tie carries H, continuous through the middle post.
- **Posts are loaded concentrically. Sizes are as modeled** (NDS 4.1.5.4): section properties use `actual_width_m` × `actual_depth_m`.
- **Tributaries** (roof loads on the horizontal projection; a sloped-area dead load divided by cos θ): the floor spans along X between joists and the Level 1 Y beams, each carrying half of each gap beside it; each purlin carries its strip up the slope, from the midpoint to the support below (the eave wall line for p1) to the midpoint to the purlin above, the top purlin to the ridge; the eave strip, from the overhang's edge to halfway to p1, loads the eave X beam on that line; beyond an end rafter, the gable overhang's strips are added to that rafter at each purlin, and the eave strip's gable extension to the corner post; a Level 1 wall loads the Level 1 beam under it over its extent; every member's self-weight is a uniform load on it, or a load on the post.
- **What a member needs:** each load carries the inputs it needs (the site's snow load for any roof load; a density; a build-up; a supported layout), and a member needs everything its loads need, so a missing input reaches exactly the members it loads ([D152](../product/decisions/D152-vs04-checks-without-a-site.md)).

### 3.2 Load values (ANL-001 §7)

| Load | Value | Basis |
|---|---|---|
| D, members | volume × density (§5.2) × g | D133 |
| D, Level 1 walls | gross area × Σ (layer thickness × density), the framing layer at its fill's density, plus each framing piece's volume × density | D133; openings not deducted, pieces counted over the fill |
| D, build-ups | the dead-load table's roof row (per sloped area) and floor row | D133 |
| L | 40 psf on every floor, not reduced | Table 4.3-1, "all other areas" |
| Lr | 20 psf, not reduced | Table 4.3-1 |
| S, balanced | ps = Cs · 0.7 · Ce · Ct · pg = 1.008 pg (Ce 1.2, Ct 1.2, Cs 1.0) | §7.3, §7.4; [D148](../product/decisions/D148-vs04-conservative-snow-factors.md) |
| S, unbalanced | windward 0.3 ps; leeward ps plus hd γ / √S over 8 hd √S / 3 from the ridge; hd = 1.5 √(pg^0.74 lu^0.7 W2^1.7 / γ) ft, lu = W, γ = 0.13 pg + 14 ≤ 30 pcf, W2 = 0.65; wind from either side | §7.6.1, only for ½ on 12 to 7 on 12 (tan θ within 1e-12); [D151](../product/decisions/D151-vs04-unbalanced-snow-w2.md) |
| S, minimum | pm = min(pg, 30 psf), a separate uniform case | §7.3.3, only where θ < 15° |

Units convert exactly (a fraction, rounded once): 1 psf = 0.04788025898033584 kPa, 1 psi = 0.006894757293168362 MPa (`analysis/units.py`), g = 9.80665 m/s².

### 3.3 Combinations (§2.4.1, gravity only; [D147](../product/decisions/D147-vs04-allowable-stress-design.md))

D (CD 0.9); D + L (1.0); D + Lr (1.25); D + 0.7S (1.15), each snow case; D + 0.75L + 0.75Lr (1.25); D + 0.75L + 0.75(0.7S) (1.15), each snow case. A combination applies only when every variable load in it is on the member; snow cases are never combined with each other. CD is NDS Table 2.3.2's for the shortest-duration load.

## 4. Member checks (NDS 2024, ASD)

- **Size classes** from actual sizes in inches (4.1.3): b < 4.5 Dimension; otherwise d − b > 2 Beams and Stringers, else Posts and Timbers (with 1e-6 in of tolerance, so 8 × 10 is Posts and Timbers).
- **Factors** (Table 4.3.1): CD per combination; CM, Ct, Cfu, Ci, Cr 1.0 (dry service inside the envelope; Cr because the floor surface is not modeled); CL 1.0 for d/b ≤ 4, with "ends held in position" stated where 2 < d/b ≤ 4 (4.4.1.2); CF from a dimension-lumber row, or (12/d)^(1/9) ≤ 1.0 on Fb for timbers deeper than 12 in; CP by 3.7.1 (c = 0.8).
- **Checks:** bending fb = M/S against Fb′; shear V against Vr′ = 2 Fv′ b d / 3 (no reduction within d of a support); posts fc = P/A against Fc′ = Fc · CD · CF · CP, ℓe the story height about both axes (D133); rafters' combined bending and compression by Eq. 3.9-3 (ℓe1 the rafter's length, ℓe2 the largest purlin spacing along the slope, CP from the smaller FcE; a load at or above FcE1 is "Over capacity" with no ratio); ties' tension and bending by Eq. 3.9-1; deflection ([D150](../product/decisions/D150-vs04-deflection-limits.md)): live (L, Lr, or 0.7S) against span/360 for floors and span/240 for roof members, total Kcr · Δ_D + Δ_live against span/240 and span/180, with Kcr 1.5 for Dimension and 2.0 for timbers, the limits cited as IBC 2024 Table 1604.3's commonly used ones, never as code.
- **Numerics:** the largest moment of a span is exact (at a support, a point load, a load's end, or zero shear); deflection is the exact elastic curve at 101 evenly spaced points, the largest of the combined curve (Kcr · Δ_D(x) + Δ_live(x)); rafters' deflection is perpendicular to the member over its length.
- **Outside the method:** ℓe/d > 50, or d/b > 4 on a bending member: "Not checked: Outside the range the method covers".
- **A member's result** is "Over capacity" when any ratio exceeds 1.0, compared as doubles; its governing check is the largest ratio.

## 5. Tables

Small versioned JSON files in `backend/src/homedesign/analysis/data/`, values kept as published and converted once to SI. A version identifies its rows exactly. `HOMEDESIGN_ANALYSIS_TABLES` chooses `real` (the default) or `test`, read by `AnalysisSettings.from_env` and wired by `api` (an invalid value refuses to start); `scripts/dev.sh`, the end-to-end server, CI, and the tests use `test`.

### 5.1 Design values

One row per species, size class, and grade, each value (Fb, Ft, Fv, Fc⊥, Fc, E, Emin) in psi with its citation, a `lowest` mark, and dimension lumber's size factors. **Grade:** the member's `Material.grade` when it names a row; otherwise the species and class's `lowest` row, labeled "Checks assume the lowest structural grade; graded timber may do better" (D133). The **real table (`nds-2024-design-values`) has no rows** until AWC's permission (D132) and the ASCE 7-22 confirmation (D155). The **test table (`test-design-values`)**: eastern white pine Dimension No. 3 (400, 250, 100, 300, 500, 900,000, 330,000 psi; CF 1.0), Beams and Stringers No. 2 (700, 350, 100, 300, 450, …), Posts and Timbers No. 2 (600, 400, 100, 300, 500, …).

### 5.2 Dead loads and densities

Timber by species, other materials by `Material.name`, and the roof (per sloped area) and floor build-ups. A material's own `density_kg_m3` is used instead, marked "design" in the basis (D075). **Real rows only from public-domain sources** ([D154](../product/decisions/D154-vs04-dead-loads-from-public-sources.md)): eastern white pine 392 kg/m³ at 12% moisture content (*Wood Handbook*, FPL-GTR-282, 2021: Table 5–3a, p. 5–7, specific gravity 0.35; Eq. 4–14, p. 4–12; read 2026-12-09). No row for spruce-pine-fir: the handbook gives values for its member species but none for the commercial group, so choosing one would be an estimate. No row for the wall materials or the build-ups. The **test table (`test-dead-loads`)**: eastern white pine 400, spruce-pine-fir 450, straw 100, lime plaster 1,600, clay plaster 1,500, wood siding 500, sheathing 500, dense-pack cellulose 50, gypsum board 800 kg/m³; roof and floor build-ups 0.5 kPa.

## 6. Results and wording ([D134](../product/decisions/D134-vs04-result-wording-and-detail-levels.md))

### 6.1 Per member

Every member has exactly one result: `within_estimated_loads`, `over_capacity` (with "needs a larger member or a professional's design"), `not_checked` (one reason), or `missing_information` (what is missing). Precedence: a reason not to check (an unsupported layout, no purlins, the site needing a study, outside the method, no species) before missing information. No string says "pass", "OK", "adequate", "safe", "compliant", "verified", or "approved", or that a standard is the applicable code.

| Situation | Members | Result and wording |
|---|---|---|
| Not `vs02-frame-1` / `DETERMINISTIC_RULE`, ridge not along X, or a frame the load path cannot follow | every member | Not checked: "This frame layout is not supported by the checks" |
| No purlins | members a roof load reaches | Not checked: "Nothing in the design carries the roof surface between rafters (no purlins)" |
| Sills; knee braces | those | Not checked: "Sills bear on the foundation, which is not modeled"; "Knee braces resist wind and other sideways loads, which are not checked yet" |
| No species | that member | Not checked: "The material is not a timber species the checks know" |
| No site | members a roof load reaches | Missing information: "No site set: the snow load depends on where the house is" |
| `not_available` | the same | Missing information: "The site's snow load is not available: " + "the snow-load lookup is not set up" (`not_configured`), "the lookup failed; set the site again to retry" (`service_failed`, `limit_at_service`), or "the lookup gave no usable snow load" (`no_value`, `unrecognized_reply`) |
| `case_study`; `alaska_local_values`; another standard or risk category | the same | Not checked: "This site needs a site-specific snow study"; "Alaska's local snow values are not supported"; "The site's snow load is not for ASCE/SEI 7-22, Risk Category II, which the checks use" |
| No design-value row; a grade without a row | that member | Missing information: "design values for eastern white pine, Beams and Stringers"; "design values for this grade (…) of …" |
| A missing density or build-up | members it loads | Missing information: "the weight of straw", "the weight of the roof build-up", … |

The elevation is recorded, never used.

### 6.2 Summary and the not-checked list

Counts of each result and the connections (all not checked), with text such as "108 members checked: 61 within estimated loads, 47 over capacity; 85 members and all 312 connections not checked" (prefixed with "N members missing information; " when there are any). No verdict for the house. Every payload lists what is not checked: wind and seismic, connections and bearing, sills and foundations, knee braces, snow drifts and rain-on-snow, the overhangs as cantilevers and ice dams, concentrated and partial loads, vibration, and fire, and the roof surface.

## 7. The `structural_checks` artifact

`analysis`, `structural-checks-vs04`, version `"1"`, method `anl-gravity-1`; last in the manifest order. Always `CURRENT` when derived (missing inputs are member results); `FAILED` only for a derivation error. The payload is [artifacts.md](artifacts.md) §8A.

### 7.1 Envelope

`suitability: "preliminary"`, every claim false, and the warnings, in order: `PRELIMINARY_UNVERIFIED`; `ANALYSIS_NOT_VERIFIED` with D134's standing notice ("Automated estimate on assumed loads and materials. Not reviewed by a licensed engineer, and not a code-compliance check. Have a licensed professional review the design before building."); `TEST_VALUES` ("Test values, not real data: these results say nothing about a real building.") when a test table is read or a site result's `source.test_values` is true. `payload.assurance` is `"automated-preliminary"`.

### 7.2 Selection (D061)

From the snapshot, no upstream artifact: the rule version and generation mode; the roof's `ridge_axis`, `pitch_rad`, `eave_overhang_m`; per member except sills `id`, `generation_key`, `role`, `start_m`, `end_m`, the section's `actual_width_m` and `actual_depth_m`, and the material's `species`, `grade`, `density_kg_m3`; per sill only `id`, `generation_key`, `role` (its "Not checked" row); the number of connections; per wall on a level with index ≥ 1 its `generation_key`, `start_m`, `end_m`, `height_m`, layers (`thickness_m` and the material's `name`, `species`, `density_kg_m3`; not `function`), and its framing's volume per material (summed by the selector). Not selected: a sill's section or material, Level 0 walls and pieces, openings, connections' contents, levels, the footprint, frame parameters, the `WallSystem`.

### 7.3 Fingerprint and staleness

The selection, generator, and model schema version, plus external inputs: `site` (`SiteInputs.fingerprint_fragment()`'s whole value, or null), `snow_retrieved_on` (the UTC day of a `found` snow load's `retrieved_at`, else null; D153), and `tables` (each table's `table`, `version`, `test_values`); the rows reach the builder as `_tables`. Never the coordinates, `set_at`, or the full `retrieved_at`. Setting, replacing, or deleting the site, or switching tables, creates no revision and stales only `structural_checks`; repeating a lookup with the same values, or moving to a point with identical results on the same day, stales nothing. **Exactness** (D061, AC2-04): the payload changes exactly when the fingerprint does, including while results are "Missing information": a member without a calculation echoes its own inputs (length, b × d, tributary), and the basis records the pitch, the overhang, and each Level 1 wall's quantities. Reading a stale artifact derives it again, or reuses a stored row with the same fingerprint (so deleting a site makes a revision whose no-site row is still stored `CURRENT` at once).

### 7.4 Privacy (D131)

`analysis` imports nothing from `project`, `api`, or `ai`, and from `site` only `site.inputs` and `site.providers`' result types (an `ast` test); it never receives a `SitePoint`. The payload records the derived values used (ground snow load as reported and in kPa, the elevation, their sources and statuses, a found load's day), never a coordinate. `analysis` logs nothing.

## 8. Limitations (ANL-001)

- ASCE 7-22's and IBC 2024's values come from cited secondary sources until confirmed ([D155](../product/decisions/D155-vs04-confirming-asce-7-22-values.md)).
- Real projects read "Missing information" until the real design-value table has rows (AWC's permission, D132) and the dead-load table has the rows no public-domain source gave (spruce-pine-fir, the wall materials, the build-ups; D154).
- The method is `vs02-frame-1`'s frame only: single spans, a determinate tied arch, concentric posts. A frame with other geometry (a ridge along Y, a missing support) is "Not checked".
- Wind, seismic, uplift, lateral design, connections, bearing, foundations, and drifts beyond the gable's unbalanced load are not checked (§6.2).
