# Derived artifacts — DTO specification (VS-01, version 2 payloads for VS-02, VS-02b walls)

**Version:** 0.4 draft (2026-11-22)  
**Status:** Confirmed for VS-01 ([D027](../product/decisions/D027-vs01-artifact-dtos.md)); version 2 payloads (generator version `"2"`) for the complete VS-02 frame and its connections, from [ART-002](../implementation/tasks/ART-002.md) and [D060](../product/decisions/D060-vs02-artifact-payloads.md). **VS-02b (implemented 2026-11-22):** a fifth artifact, `assembly_schedule` (generator version `"1"`), walls and wall framing in `plan2d` and `mesh3d`, and wall estimate lines (generator versions `"3"`), from [ART-003](../implementation/tasks/ART-003.md) and [D082](../product/decisions/D082-vs02b-framing-layer-fill-quantity.md)–[D086](../product/decisions/D086-vs02b-wall-framing-ids-in-views.md); marked "VS-02b" in each section below. Payloads are display and reporting views, not the authoritative building model and not construction documents.  
**Related:** [building model](building-model.md), [dependencies](dependencies.md), [interfaces](interfaces.md), [geometry](geometry.md), [D025](../product/decisions/D025-reference-house-001-vs01-fixture.md), [D026](../product/decisions/D026-canonical-units-identity-persistence.md).

## 1. Artifact types

Stable `artifact_type` keys, used in URLs, manifests, previews, and dependency nodes:

| `artifact_type` | Owner module | VS-01 purpose |
|---|---|---|
| `plan2d` | `geometry` | Plan display geometry and explicit dimensions |
| `mesh3d` | `geometry` | Display primitives for interactive 3D (not a CAD kernel) |
| `timber_schedule` | `timber` | Member inventory, reference-axis lengths, aggregates |
| `preliminary_estimate` | `estimating` | Preliminary cost of the frame and walls by category, as low–high ranges, from the price table and the owner's overrides; a total only when nothing is missing (§8; EST-002) |
| `assembly_schedule` (VS-02b) | `assemblies` | Walls, openings, wall framing pieces, aggregates, assumptions, and D071's thermal figures (§7A) |
| `structural_checks` (VS-04) | `analysis` | Site-informed gravity loads and NDS 2024 member checks: one result per member in D134's words, with everything an engineer needs to redo each check (§8A) |
| `embodied_carbon` (VS-04) | `estimating` | Embodied carbon of the frame and walls, A1–A3, as low–high ranges from the carbon table and the owner's carbon book, with the carbon stored in straw and timber beside it and never subtracted; a total only when nothing is missing (§8B; ENV-001) |

**Order (VS-04):** `plan2d`, `mesh3d`, `timber_schedule`, `assembly_schedule`, `preliminary_estimate`, `structural_checks`, `embodied_carbon` ([D070](../product/decisions/D070-vs02b-quantities-and-outputs.md); [ART-003](../implementation/tasks/ART-003.md) §8.2; [ANL-001](../implementation/tasks/ANL-001.md) §11.1 and [ENV-001](../implementation/tasks/ENV-001.md) §12 append the last two). Do not emit empty IFC or approval artifacts.

## 2. Common envelope

Every artifact response, including 202 bodies, uses this envelope. `payload` is present only when `status` is `CURRENT` for the requested revision.

```json
{
  "artifact_type": "timber_schedule",
  "schema_version": 1,
  "project_id": "17ac32e0-0b3b-518e-b568-adf98f41bcd0",
  "source_revision_id": "01b311c6-7a51-528d-befe-b2e592819b66",
  "head": true,
  "generator_id": "schedule-vs01",
  "generator_version": "2",
  "input_fingerprint": "sha256:…",
  "generated_at": "2026-11-16T00:00:00Z",
  "status": "CURRENT",
  "suitability": "preliminary",
  "claims": {
    "structurally_verified": false,
    "construction_approved": false,
    "permit_ready": false
  },
  "warnings": [
    {
      "code": "PRELIMINARY_UNVERIFIED",
      "message": "Framing and estimates are preliminary. Structural adequacy has not been assessed."
    }
  ],
  "error": null,
  "payload": {}
}
```

`head` is `true` only when `source_revision_id` is the project's current head at the time of the request. An artifact requested for an older revision is served with `head: false` (§4; approved from [ART-001](../implementation/tasks/ART-001.md) §8, item 4).

### 2.1 Status

Same machine as [dependencies](dependencies.md#3-artifact-status-machine), plus estimate coverage:

| Status | Meaning | HTTP for `GET …/artifacts/{type}` |
|---|---|---|
| `MISSING` | Never computed for this revision | 202 with envelope, `payload` omitted |
| `QUEUED` / `COMPUTING` | Derivation in flight | 202, `payload` omitted |
| `CURRENT` | Fingerprint matches the inputs for `source_revision_id`, whether the payload was derived for this revision or reused from another revision of the project with the same fingerprint (§2.3) | 200 with `payload` |
| `FAILED` | Derivation failed; semantic model unchanged | 200 envelope with `error`; or 503 if the failure is a dependency outage. Never invent geometry or totals |
| `STALE` | Newer applicable inputs exist for this project head | Never returned as the current artifact for head. Manifest may list `STALE` |
| `UNAVAILABLE` | Inputs insufficient (VS-01: no unit prices for the estimate) | 200 envelope, `payload` may list unpriced quantities; no grand total |
| `SUPERSEDED` | A newer computation finished; this result must not be published | Not served |

A `FAILED` envelope's `error` is `{code, message}` with code `DERIVATION_FAILED` (the derivation raised or produced a payload that is not I-JSON) or `UPSTREAM_NOT_CURRENT` (a declared dependency, such as the schedule for the estimate, is not `CURRENT`). Messages never expose internals. The manifest only reports stored state and never derives. Reading an individual artifact derives it when it is `MISSING` or `STALE` ([ART-001](../implementation/tasks/ART-001.md) §4, §6).

`CURRENT` requires `input_fingerprint` to match the latest applicable inputs **for that artifact**. Matching `source_revision_id` alone is not enough when price books or generator versions differ.

### 2.2 Suitability (AC-08)

`suitability` is always `"preliminary"` in VS-01. `claims.*` are always `false`. The UI must label framing and estimates as preliminary, not verified or construction-approved. Do not omit `PRELIMINARY_UNVERIFIED`.

**VS-04 (`structural_checks`, [ANL-001](../implementation/tasks/ANL-001.md) §11.1):** every envelope also carries `ANALYSIS_NOT_VERIFIED` after `PRELIMINARY_UNVERIFIED`, with D134's standing notice as its message, and its payload states `assurance: "automated-preliminary"`. A derived envelope adds `TEST_VALUES` ("Test values, not real data: these results say nothing about a real building.") when it read a test table or a site result whose `source.test_values` is true ([analysis.md](analysis.md) §7.1).

**VS-04 (`preliminary_estimate`, [EST-002](../implementation/tasks/EST-002.md) §12.1):** the envelope adds `TEST_VALUES` ("Test values, not real data: these prices say nothing about a real building's cost.") last, when the test price table is in effect (§8.1).

**VS-04 (`embodied_carbon`, [ENV-001](../implementation/tasks/ENV-001.md) §12.1):** after `PRELIMINARY_UNVERIFIED`, in order: `CARBON_INPUTS_MISSING` ("Some carbon factors are missing information; no total is reported for what they affect.") when the missing list is not empty; `CARBON_ROWS_UNUSED` when a carbon book row names a material or connection type not in the design; `TEST_VALUES` ("Test values, not real data: these factors say nothing about a real building's carbon.") when the test carbon table is in effect (§8B).

### 2.3 Fingerprint

`input_fingerprint` is `sha256:` plus lowercase hex of SHA-256 over the canonical input object for that generator ([D056](../product/decisions/D056-dependency-selectors.md), [D061](../product/decisions/D061-vs02-selector-contents.md), [DEP-001](../implementation/tasks/DEP-001.md) §5):

```json
{"selection": { "…": "§2.5" }, "generator_id": "plan2d-vs01", "generator_version": "2", "model_schema_version": 2}
```

- `preliminary_estimate` adds its external inputs ([EST-002](../implementation/tasks/EST-002.md) §12.4): `"price_table": {table, version, test_values}` and `"overrides": {price_book_id, price_book_version}`, or `"overrides": null` with no book. The rows reach the builder as context (`_table`, `_book`), fixed by the identities: a table version, or a book version, identifies its rows exactly. Setting a book, switching `HOMEDESIGN_ESTIMATING_TABLES`, or a new table version stales only the estimate. (Before version 4 the inputs were `{price_book_id, price_book_version, as_of, currency}`.)
- **`embodied_carbon`** ([ENV-001](../implementation/tasks/ENV-001.md) §12.4) adds `"carbon_table": {table, version, test_values}` and `"overrides": {carbon_book_id, carbon_book_version}`, or `"overrides": null` with no carbon book; the rows reach the builder as `_table` and `_book`. Setting a carbon book or a new carbon table version stales only `embodied_carbon`; switching `HOMEDESIGN_ESTIMATING_TABLES` stales it and the estimate; a price book stales only the estimate.
- **The site** (VS-04, [SITE-001](../implementation/tasks/SITE-001.md) §8.2): an artifact that reads the site adds `SiteInputs.fingerprint_fragment()` as an external input: `{"site": null}` with no site, otherwise `{"site": {"snow": {status, reason, standard, risk_category, ground_snow_load_kpa, reported, source}, "elevation": {status, reason, elevation_m, reported, source}}}`, restricted to exactly the fields its builder reads ([D061](../product/decisions/D061-vs02-selector-contents.md)'s exactness). Never `retrieved_at`, `set_at`, or the coordinates: moving the site to a point with the same results, or repeating a lookup that returns the same values, stales nothing. Setting, replacing, or deleting the site creates no revision; only the artifacts that read it become `STALE`, as with the price book.
- **`structural_checks`** ([ANL-001](../implementation/tasks/ANL-001.md) §11.4) is the one artifact that reads the site, and holds every field of the fragment, plus `"snow_retrieved_on"`, the UTC day (`YYYY-MM-DD`) of a `found` snow load's `retrieved_at` or null ([D153](../product/decisions/D153-vs04-snow-lookup-date-in-checks.md)), and `"tables": {"design_values": {table, version, test_values}, "dead_loads": {table, version, test_values}}`; the tables' rows reach the builder as `_tables` (context only, fixed by the versions). Switching `HOMEDESIGN_ANALYSIS_TABLES` stales only `structural_checks`.
- The object holds no `revision_id`, no snapshot, no `project_id`, and no selector version. A selector change changes fingerprints, so stored rows read as `STALE` and are recomputed on read, as after a generator version change.
- **Reuse** (DEP-001 §7): when a revision's artifact has the fingerprint and generator version of a stored `CURRENT` or `UNAVAILABLE` row of any revision **of the same project**, that row is copied for the new revision (payload, warnings, and `generated_at` included) instead of being derived again. `FAILED` rows are never copied. The envelope is the new revision's own: `source_revision_id` and `head` name the requested revision (AC-07). Lazy recompute on read uses the same lookup; the manifest never derives or copies.
- **Candidate artifacts** (VS-03 [D094](../product/decisions/D094-vs03-inspecting-a-proposal.md); VS-04 [ALT-001](../implementation/tasks/ALT-001.md) §8.3): a candidate that is not a stored revision (a proposal's, or an alternative's) gets envelopes from `ArtifactService.candidate_envelopes`, which writes nothing. Each requested type's dependencies are derived first, in the registry's order, and passed to its selector, as `impact` does for the candidate side, so the estimate, the checks, and the carbon artifact of a candidate are derived from that candidate's schedules. The envelope has `source_revision_id` the candidate's (unstored) revision and `head: false`. For an alternative ([alternatives.md](alternatives.md) §7), a stored row of the project with the same type, fingerprint, and generator version is used instead of deriving (the reuse lookup above, `generated_at` included); nothing is stored. Because an alternative's candidate holds the IDs its chosen revision will hold, its payloads and fingerprints equal, byte for byte, those of the revision that choosing it creates, with the same tables, overrides, and site (D139). The proposal views (`plan2d`, `mesh3d`) derive afresh, as before.

*Before VS-02* (ART-001 §8, item 3), the input object held `revision_id` and the whole snapshot, so fingerprints never matched across revisions and every revision derived its artifacts afresh.

Canonical bytes: RFC 8785 JSON Canonicalization Scheme, UTF-8 ([D029](../product/decisions/D029-canonical-json-rfc8785.md)). Object keys are ordered by JCS, arrays keep their documented order, and `null` is preserved. Selections hold no derived artifacts, except the estimate's copy of the schedule's three lists (§2.5).

### 2.4 Coordinates and units

Payload geometry uses D026: meters, +X east, +Y north, +Z up, radians. Display conversion to feet-inches is a UI concern. Payloads include `"units": "m"` (or a units object on the schedule/estimate). Measurements in the plan are explicit `value_m` fields, never pixel lengths.

### 2.5 Selections (VS-02)

Each derivation declares a pure **selector**: it extracts exactly the values its builder reads, after the projections the builder itself applies, and nothing else ([D061](../product/decisions/D061-vs02-selector-contents.md)). The builder takes the selection as its only model input. The selectors are the dependency graph ([dependencies.md](dependencies.md) §2). Arrays of members and connections are in `generation_key` order; numbers are the stored doubles.

| Artifact | Selection |
|---|---|
| `plan2d` | `footprint` (`origin_m`, `width_m`, `depth_m`, `rotation_rad`); `levels` (both IDs and elevations, Level 1's `story_height_m`); `roof.eave_overhang_m`; per member `id`, `generation_key`, `role`, `start_xy_m`, and `end_xy_m` except for posts; per connection `id`, `generation_key`, `junction_class`, `connection_type`, `xy_m`, `entering_member_id` |
| `mesh3d` | `footprint` (`origin_m`, `width_m`, `depth_m`); `levels` (elevations, Level 1's `story_height_m`); `roof` (`ridge_axis`, `pitch_rad`, `eave_overhang_m`); per member `id`, `generation_key`, `role`, `start_m`, `end_m`, and its section's `actual_width_m` and `actual_depth_m` (not its `section_id`); per connection `id`, `generation_key`, `junction_class`, `connection_type`, `location_m` |
| `timber_schedule` | per member `id`, `generation_key`, `role`, `length_m` (its reference-axis length, not its axis), `section_id`, `nominal_label`, `material_id`, `species`, `grade`; per connection `id`, `generation_key`, `junction_class`, `connection_type`, `member_ids` |
| `preliminary_estimate` | `{"timber_schedule": {aggregates, connection_aggregates, assumptions}}`, copied from the same revision's schedule payload, or `{"timber_schedule": null}` when the schedule is not `CURRENT`. It reads no snapshot. The price book is an external input (§2.3) |

**VS-02b selections ([ART-003](../implementation/tasks/ART-003.md) §8.1).** The version 2 contents above are unchanged, and `timber_schedule`'s selection and generator version (`"2"`) do not change:

| Artifact | Added to the selection |
|---|---|
| `plan2d` | Per wall `id`, `generation_key`, `level_id`, `start_xy_m`, `end_xy_m`, `outward_xy`, and its definition's `exterior_m` and `interior_m` (§5, computed by the selector); per opening `id`, `wall_id`, `opening_kind`, `offset_m`, `width_m`; per piece `id`, `generation_key` (for order), `wall_id`, `piece_kind`, and its plan projection |
| `mesh3d` | Per wall `id`, `generation_key`, `start_m`, `end_m`, `height_m`, `outward_xy`, and its definition's layers (`name`, `function`, `thickness_m`, the framing layer's index); per opening `id`, `wall_id`, `opening_kind`, `offset_m`, `width_m`, `sill_height_m`, `height_m`; per piece `id`, `generation_key`, `wall_id`, `piece_kind`, `start_m`, `end_m`, `section_in_plane_m`, `section_through_wall_m` |
| `assembly_schedule` | Per wall `id`, `generation_key`, `level_id`, `level_index`, `elevation_side`, `assembly_definition_id`, `length_m`, `height_m`, and `framing_face_area_m2` (computed by the selector); per opening `id`, `opening_kind`, `wall_id`, `width_m`, `height_m`, `has_jacks` (from the pieces); per piece `id`, `generation_key`, `wall_id`, `piece_kind`, `opening_id`, `section_id`, `nominal_label`, `material_id`, `species`, `grade`, `length_m`; per definition in use, what §7A prints |
| `preliminary_estimate` | `{"timber_schedule": {…}, "assembly_schedule": {layer_aggregates, framing_aggregates, assumptions}}`, each copied from the same revision's payload, or `null` when not `CURRENT` |

Not selected: the `WallSystem` record, unused definitions, opening positions in the schedule, and piece positions anywhere but the views.

**VS-04 selection ([ANL-001](../implementation/tasks/ANL-001.md) §11.3; [analysis.md](analysis.md) §7.2).** `structural_checks` selects from the snapshot, no upstream artifact: `{frame: {generation_rule_version, generation_mode}, roof: {ridge_axis, pitch_rad, eave_overhang_m}, members, sills, connection_count, walls}`. `members` (every member but sills, by key): `id`, `generation_key`, `role`, `start_m`, `end_m`, the section's `actual_width_m` and `actual_depth_m`, and the material's `species`, `grade`, `density_kg_m3`. `sills`: `id`, `generation_key`, `role` only (each prints a "Not checked" row; nothing computed reads them). `connection_count`: the number of connections, all "not checked" (retyping one changes nothing). `walls` (Level 1 and above, by key): `generation_key`, `start_m`, `end_m`, `height_m`, `layers` (`thickness_m` and the material's `name`, `species`, `density_kg_m3`; not `function`, which nothing reads), and `framing` (the pieces' volume per material, summed by the selector in the pieces' order, with the material: moving an opening, or trading one cripple's length for another's, changes nothing the checks read unless a volume changes). Not selected: a sill's section or material, Level 0 walls and their pieces, openings, connections' contents, levels, the footprint, frame parameters, and the `WallSystem`.

**VS-04 selections ([ENV-001](../implementation/tasks/ENV-001.md) §5, §12.3; [D165](../product/decisions/D165-vs04-volumes-on-the-schedules.md)).** `timber_schedule` (version 3) adds per member the material's `material_name` and the section's `actual_width_m` and `actual_depth_m`; `assembly_schedule` (version 2) adds the same per piece. `preliminary_estimate` leaves the aggregates' new `material_name` and `volume_m3` out of its copy (it reads neither, D061), so its selection is unchanged. `embodied_carbon` selects from the two schedules' outcomes, projected to what it reads: `{"timber_schedule": {aggregates: [{role, nominal_section, material_name, volume_m3}], connection_aggregates: [{connection_type, count}], assumptions}, "assembly_schedule": {layer_aggregates: [{assembly_label, layer, function, material_name, volume_m3}], framing_aggregates: [{piece_kind, nominal_section, material_name, volume_m3}], assumptions}}`, each `null` when that schedule is not `CURRENT`. Not counts, lengths, areas, or thicknesses: an edit that changes none of the volumes (moving an opening, when no sum moves in its last bit) stales nothing here. It reads nothing of the site.

No selection holds the `TimberGrid`, the `FrameSystem`, unused sections and materials, record `schema_version` fields, or revision metadata: their effects reach payloads only through the members and connections. The exact shapes, with examples, are in [DEP-001](../implementation/tasks/DEP-001.md) §4.2.

## 3. Manifest

`GET /api/v1/projects/{id}/artifacts?revision_id={rev}`

`revision_id` omitted means project head. Response: envelope-like records **without** `payload`, plus a top-level `head` flag for the requested revision.

```json
{
  "project_id": "17ac32e0-0b3b-518e-b568-adf98f41bcd0",
  "revision_id": "01b311c6-7a51-528d-befe-b2e592819b66",
  "head": true,
  "artifacts": [
    {"artifact_type": "plan2d", "status": "CURRENT", "source_revision_id": "01b311c6-7a51-528d-befe-b2e592819b66", "generator_version": "2", "input_fingerprint": "sha256:…"},
    {"artifact_type": "mesh3d", "status": "COMPUTING", "source_revision_id": "01b311c6-7a51-528d-befe-b2e592819b66", "generator_version": "2", "input_fingerprint": null},
    {"artifact_type": "timber_schedule", "status": "CURRENT", "source_revision_id": "01b311c6-7a51-528d-befe-b2e592819b66", "generator_version": "2", "input_fingerprint": "sha256:…"},
    {"artifact_type": "assembly_schedule", "status": "CURRENT", "source_revision_id": "01b311c6-7a51-528d-befe-b2e592819b66", "generator_version": "1", "input_fingerprint": "sha256:…"},
    {"artifact_type": "preliminary_estimate", "status": "UNAVAILABLE", "source_revision_id": "01b311c6-7a51-528d-befe-b2e592819b66", "generator_version": "3", "input_fingerprint": "sha256:…"}
  ]
}
```

All five types appear on every revision manifest, `assembly_schedule` included since VS-02b (D070, amending VS-01's four). Commit responses use the same five keys in `artifact_statuses` (status only; no payload).

## 4. View consistency (AC-01, AC-02, AC-07)

The browser may render 2D and 3D together only when `plan2d` and `mesh3d` share the same `source_revision_id` and both are `CURRENT`. If either is `COMPUTING`, `STALE`, or `FAILED`, the UI must show that status and must not pair a current view with a previous revision’s geometry.

Historical `GET` with an explicit `revision_id` returns the artifact **for that revision**. That payload may be `CURRENT` for the requested revision after head has moved; it must not be labeled as the live project head, and its envelope carries `head: false`.

## 5. `plan2d` payload

`generator_id`: `plan2d-vs01`. `generator_version`: `3` (version 2: [ART-002](../implementation/tasks/ART-002.md) §4, [D060](../product/decisions/D060-vs02-artifact-payloads.md); version 3 adds walls and wall framing, [ART-003](../implementation/tasks/ART-003.md) §5).

Four planes, each with one array per member role and a `connections` array. Every plane has every array; arrays with no members are empty. Abridged to one entry per array for Reference House 001 v2:

```json
{
  "units": "m",
  "planes": [
    {
      "plane_id": "level-0",
      "level_id": "bb53ff6a-c109-5f1a-a6fb-e16fd8d7f4ed",
      "z_m": 0.0,
      "posts": [{ "member_id": "…", "generation_key": "frame/x0/y0/level-0/post", "xy_m": [0.0, 0.0] }],
      "beams": [],
      "sills": [{ "member_id": "…", "generation_key": "frame/axis-x/y0/x0-x1/plane-L0/sill", "start_xy_m": [0.0, 0.0], "end_xy_m": [3.6575999999999995, 0.0] }],
      "joists": [], "braces": [], "rafters": [], "purlins": [],
      "connections": [
        {
          "connection_id": "…",
          "generation_key": "connection/post-sill/frame/axis-y/x0/y0-y1/plane-L0/sill/frame/x0/y0/level-0/post",
          "junction_class": "post-sill",
          "connection_type": "PEGGED_MORTISE_TENON",
          "xy_m": [0.0, 0.0]
        }
      ]
    },
    {
      "plane_id": "level-1",
      "level_id": "85281672-fc1f-5723-a2e1-f85e25b1d336",
      "z_m": 3.048,
      "posts": [{ "member_id": "…", "generation_key": "frame/x0/y0/level-1/post", "xy_m": [0.0, 0.0] }],
      "beams": [{ "member_id": "…", "generation_key": "frame/axis-x/y0/x0-x1/plane-L1/beam", "start_xy_m": [0.0, 0.0], "end_xy_m": [3.6575999999999995, 0.0] }],
      "sills": [],
      "joists": [{ "member_id": "…", "generation_key": "frame/axis-y/x0-x1/j1/y0-y1/plane-L1/joist", "start_xy_m": [0.6096, 0.0], "end_xy_m": [0.6096, 3.6576] }],
      "braces": [{ "member_id": "…", "generation_key": "frame/axis-x/y0/x0-x1/plane-L1/brace/x0", "start_xy_m": [0.0, 0.0], "end_xy_m": [0.9144, 0.0] }],
      "rafters": [], "purlins": [],
      "connections": ["… 162 markers: post-beam, brace, joist-beam"]
    },
    {
      "plane_id": "eave", "level_id": null, "z_m": 5.7912,
      "posts": [], "beams": ["… 17"], "sills": [], "joists": [], "braces": ["… 34"], "rafters": [], "purlins": [],
      "connections": ["… 102 markers: post-beam, brace"]
    },
    {
      "plane_id": "roof",
      "level_id": null,
      "z_m": 5.7912,
      "posts": [], "beams": [], "sills": [], "joists": [], "braces": [],
      "rafters": [{ "member_id": "…", "generation_key": "frame/roof/x0/north/principal-rafter", "start_xy_m": [0.0, 7.3152], "end_xy_m": [0.0, 3.6576] }],
      "purlins": [{ "member_id": "…", "generation_key": "frame/roof/x0-x1/north/p1/purlin", "start_xy_m": [0.0, 6.096], "end_xy_m": [3.6575999999999995, 6.096] }],
      "connections": ["… 36 markers: rafter-peak, rafter-foot, purlin-rafter"]
    }
  ],
  "footprint": {
    "origin_m": [0.0, 0.0],
    "width_m": 10.9728,
    "depth_m": 7.3152,
    "rotation_rad": 0.0,
    "ring_m": [[0.0, 0.0], [10.9728, 0.0], [10.9728, 7.3152], [0.0, 7.3152]]
  },
  "roof_plan": {
    "ridge_m": { "start_xy_m": [0.0, 3.6576], "end_xy_m": [10.9728, 3.6576] },
    "eave_ring_m": [[0.0, -0.6096], [10.9728, -0.6096], [10.9728, 7.9248], [0.0, 7.9248]]
  },
  "dimensions": [
    { "id": "footprint-width", "start_m": [0.0, 0.0], "end_m": [10.9728, 0.0], "value_m": 10.9728 },
    { "id": "footprint-depth", "start_m": [0.0, 0.0], "end_m": [0.0, 7.3152], "value_m": 7.3152 }
  ]
}
```

(Strings such as `"… 17"` stand for omitted entries; a payload never contains them.)

**Planes and members** (ART-002 §4.1). The role picks the array and a key segment picks the plane:

| Plane | `level_id` | `z_m` | Arrays (key segment) | Reference House 001 v2 |
|---|---|---|---|---|
| `level-0` | Level 0 | Level 0 elevation | `posts` (`/level-0/post`), `sills` (`/plane-L0/sill`) | 12 posts, 17 sills |
| `level-1` | Level 1 | Level 1 elevation | `posts` (`/level-1/post`), `beams` (`/plane-L1/beam`), `joists` (`/plane-L1/joist`), `braces` (`/plane-L1/brace/`) | 12, 17, 30, 34 |
| `eave` | `null` | `z_eave` | `beams` (`/plane-eave/beam`), `braces` (`/plane-eave/brace/`) | 17, 34 |
| `roof` | `null` | `z_eave` | `rafters` (`PRINCIPAL_RAFTER`, `/principal-rafter`), `purlins` (`PURLIN`, `/purlin`) | 8, 12 |

- **One entry per member:** 193 for Reference House 001 v2, the same IDs as the snapshot, `mesh3d`, and `timber_schedule`. A member whose role and key match no row fails the derivation (`FAILED`, `DERIVATION_FAILED`). The role is matched first, because a joist's or brace's key also contains its beam plane's segment.
- **Shapes:** posts are `{member_id, generation_key, xy_m}`; every other array holds `{member_id, generation_key, start_xy_m, end_xy_m}`.
- **No `section_id`:** the plan reads member axes and roles, not sections, so a section change leaves `plan2d` byte-identical ([D056](../product/decisions/D056-dependency-selectors.md); ART-002 §4.3). Clients join on `member_id` with the schedule or mesh for sections.
- **The roof plane** ([D060](../product/decisions/D060-vs02-artifact-payloads.md)) is the roof framing view. Its `z_m` is `z_eave`, the plate line where the roof framing bears ([D058](../product/decisions/D058-datum-reference-axes.md)). Rafters and purlins rise from it; their entries are plan projections. A rafter projects from the wall line to the ridge line.

**Connection markers** (ART-002 §4.2): `connections` holds one marker per `Connection`, `{connection_id, generation_key, junction_class, connection_type, xy_m}`.

- **Plane:** the plane of the **entering** member (`member_ids[1]`, [D059](../product/decisions/D059-vs02-junction-rules-connection-type-command.md)). So `post-sill` is on `level-0`; `post-beam`, `brace`, and `joist-beam` on their member's plane; `rafter-foot`, `rafter-peak`, and `purlin-rafter` on `roof`.
- **Position:** `xy_m` is the plan projection of the record's `location_m`.
- **Reference House 001 v2:** 12 on `level-0`, 162 on `level-1` (34 post-beam, 68 brace, 60 joist-beam), 102 on `eave` (34 post-beam, 68 brace), and 36 on `roof` (4 peak, 8 foot, 24 purlin-rafter): 312 in all.
- **Coincident markers** are all kept (up to eight share an interior Level 1 station). How to draw them is the client's concern (`UI-003`).
- **No `member_ids`:** the schedule lists them (§7), and clients join on `connection_id`.

`footprint.ring_m` is the wall rectangle, counterclockwise from origin, **not** including eave overhang. `roof_plan.eave_ring_m` includes the 2'-0" north/south overhang (D025).

Further rules ([GEOM-001](../implementation/tasks/GEOM-001.md) §3, approved as §7 item 4; ART-002 §4):

- **Ordering:** planes in the order `level-0`, `level-1`, `eave`, `roof`. Within each plane, every member array and `connections` is sorted by `generation_key` (UTF-16 code units).
- **Positions:** a post's `xy_m` is its `start_m` x and y. Every other entry's `start_xy_m` and `end_xy_m` are the plan projections of its `start_m` and `end_m`. No plan position depends on the roof pitch.
- **Roof plan:** the ridge runs along X at `y = origin_y + depth_m / 2`, from `origin_x` to `origin_x + width_m`. The eave ring extends `eave_overhang_m` to the north and south only. There is **no rake (gable-end) overhang**.

`dimensions` contains **exactly** `footprint-width` and `footprint-depth`, with `value_m` copied from the footprint, never measured from rendered geometry (AC-01). Bay and grid dimension lines are not part of the payload.

### VS-02b: walls, openings, and wall framing ([ART-003](../implementation/tasks/ART-003.md) §5)

Since generator version `3`, the `level-0` and `level-1` planes gain `walls` and `wall_framing`; every plane has both arrays, empty on `eave` and `roof`. Each wall and piece is on its own level's plane.

```json
{"wall_id": "…", "generation_key": "wall/axis-x/y0/x0-x1/level-0",
 "start_xy_m": [0.0, 0.0], "end_xy_m": [3.6576, 0.0], "outward_xy": [0.0, -1.0],
 "exterior_m": 0.2667, "interior_m": 0.254,
 "openings": [{"opening_id": "…", "opening_kind": "WINDOW", "start_xy_m": [1.0668, 0.0], "end_xy_m": [2.5908, 0.0]}]}
```

- **Layer placement** ([D083](../product/decisions/D083-vs02b-layer-placement.md)): the framing layer is centered on the reference plane (the grid line); earlier layers stack toward the exterior (away from the footprint) and later ones toward the interior. `exterior_m` and `interior_m` are the build-up's extents on each side: 10½" and 10" for `straw-bale`, 4" and 3¼" for `stud-infill`.
- **Outline and gaps:** the wall is the band from `start_xy_m` to `end_xy_m`, `exterior_m` outward and `interior_m` inward, with a gap through its full thickness at each rough opening, at `start + offset_m` and `start + (offset_m + width_m)` along the wall. Walls are sorted by key; their openings by `offset_m`, then ID.
- **Wall framing:** one entry per piece, sorted by the piece's key: vertical pieces (`STUD`, `KING`, `JACK`, `CRIPPLE`, `BUCK_JAMB`) as `{piece_id, piece_kind, xy_m}`, horizontal ones (`GIRT`, `HEADER`, `ROUGH_SILL`, `BUCK_HEAD`, `BUCK_SILL`) as `{piece_id, piece_kind, start_xy_m, end_xy_m}`. **No key and no section** ([D086](../product/decisions/D086-vs02b-wall-framing-ids-in-views.md)): clients join on `piece_id` with the assembly schedule.
- **The two switches** ([D066](../product/decisions/D066-vs02b-wall-framing.md)): `walls` and `wall_framing` are separate arrays, so "Wall layers" and "Wall framing" each hide one.

## 6. `mesh3d` payload

`generator_id`: `mesh3d-vs01`. `generator_version`: `3` (version 2: [ART-002](../implementation/tasks/ART-002.md) §5; version 3 adds walls and wall framing, [ART-003](../implementation/tasks/ART-003.md) §6).

This is a **display primitive** list. The client (or a later adapter) tessellates. It is not OpenCascade, glTF, or a Three.js scene graph.

```json
{
  "units": "m",
  "members": [
    {
      "member_id": "…",
      "generation_key": "frame/x0/y0/level-0/post",
      "role": "POST",
      "primitive": "oriented_box",
      "axis_start_m": [0.0, 0.0, 0.0],
      "axis_end_m": [0.0, 0.0, 3.048],
      "section_width_m": 0.2032,
      "section_depth_m": 0.2032
    }
  ],
  "connections": [
    {
      "connection_id": "…",
      "generation_key": "connection/rafter-peak/frame/roof/x0/south/principal-rafter/frame/roof/x0/north/principal-rafter",
      "junction_class": "rafter-peak",
      "connection_type": "BRIDLE",
      "location_m": [0.0, 3.6576, 8.5344]
    }
  ],
  "envelope": {
    "footprint_ring_m": [[0.0, 0.0], [10.9728, 0.0], [10.9728, 7.3152], [0.0, 7.3152]],
    "level_z_m": [0.0, 3.048],
    "z_eave_m": 5.7912,
    "roof": {
      "kind": "gable",
      "ridge_axis": "X",
      "pitch_rad": 0.6435011087932844,
      "ridge_start_m": [0.0, 3.6576, 8.5344],
      "ridge_end_m": [10.9728, 3.6576, 8.5344],
      "surfaces": [
        {
          "id": "south",
          "ring_m": [
            [0.0, -0.6096, 5.334],
            [10.9728, -0.6096, 5.334],
            [10.9728, 3.6576, 8.5344],
            [0.0, 3.6576, 8.5344]
          ]
        },
        {
          "id": "north",
          "ring_m": [
            [0.0, 7.9248, 5.334],
            [0.0, 3.6576, 8.5344],
            [10.9728, 3.6576, 8.5344],
            [10.9728, 7.9248, 5.334]
          ]
        }
      ]
    }
  }
}
```

Box orientation (one rule for every role; ART-002 §5.1):

- The member axis is `axis_start_m` → `axis_end_m` (the semantic `start_m` / `end_m`).
- **Vertical axis (posts):** `section_width_m` along +X, `section_depth_m` along +Y.
- **Any other axis:** `section_width_m` is horizontal and perpendicular to the axis's plan projection. `section_depth_m` is along `axis × width`, perpendicular to both, taken with a non-negative Z component.

What the rule gives each role:

| Role | Width | Depth |
|---|---|---|
| `BEAM`, `SILL`, `FLOOR_JOIST` | Horizontal, across the member | Vertical ([D053](../product/decisions/D053-reference-house-001-v2-design-intent.md): joists "depth vertical") |
| `PRINCIPAL_RAFTER` | Along X (across the bent) | Perpendicular to the roof plane (D053) |
| `KNEE_BRACE` | Perpendicular to its beam's vertical plane | In that plane, perpendicular to the brace ([D058](../product/decisions/D058-datum-reference-axes.md)) |
| `PURLIN` | Horizontal, along Y | Vertical: purlins are plumb ([D060](../product/decisions/D060-vs02-artifact-payloads.md)) |

The boxes carry `section_width_m` and `section_depth_m` only; the orientation is the rule, not a payload field. The client's `memberMatrix` (`frontend/src/views/meshScene.ts`) implements it.

`members` order: `generation_key` ascending. Count and IDs must match the semantic inventory. Envelope numbers for Reference House 001 must match D025 (ridge `z = 8.5344 m`).

**Connection markers** (ART-002 §5.2): `connections`, beside `members`, has one `{connection_id, generation_key, junction_class, connection_type, location_m}` per `Connection`, sorted by `generation_key`. `location_m` is the record's, copied exactly. There is no size, primitive, or shape: the payload says where a connection is and what type it has, and the client chooses a marker ([D054](../product/decisions/D054-vs02-connection-catalog.md)). Count and IDs equal the snapshot's connections (312 for Reference House 001 v2).

Roof surfaces ([D048](../product/decisions/D048-roof-plane-through-wall-line.md)): each plane passes through the wall line at `z_eave_m` at `pitch_rad`, so the overhang edge is at `z_eave − eave_overhang_m · tan(pitch_rad)` (5.334 m for Reference House 001) and the ridge at `z_eave + (depth_m / 2) · tan(pitch_rad)` (8.5344 m). `z_eave_m` stays the eave plate height.

### VS-02b: walls and wall framing ([ART-003](../implementation/tasks/ART-003.md) §6)

Since generator version `3`, two top-level arrays join `members` and `connections`, each sorted by key:

```json
{"wall_id": "…", "generation_key": "wall/axis-x/y0/x0-x1/level-0", "primitive": "layered_wall",
 "base_start_m": [0.0, 0.0, 0.0], "base_end_m": [3.6576, 0.0, 0.0], "height_m": 3.048, "outward_xy": [0.0, -1.0],
 "layers": [{"name": "lime-plaster", "function": "FINISH", "inner_m": 0.2286, "outer_m": 0.2667},
            {"name": "bales", "function": "FRAMING", "inner_m": -0.2286, "outer_m": 0.2286},
            {"name": "clay-plaster", "function": "FINISH", "inner_m": -0.254, "outer_m": -0.2286}],
 "voids": [{"opening_id": "…", "opening_kind": "WINDOW", "u_m": [1.0668, 2.5908], "v_m": [0.9144, 2.1336]}]}
{"piece_id": "…", "piece_kind": "KING", "wall_id": "…", "axis_start_m": [1.35255, 0.0, 0.0], "axis_end_m": [1.35255, 0.0, 3.048],
 "section_in_plane_m": 0.0381, "section_through_wall_m": 0.1397}
```

- **`walls`:** a `layered_wall` is one box per layer, along the wall from `base_start_m` to `base_end_m`, up `height_m`, and from `inner_m` to `outer_m` along `outward_xy` (D083). The framing layer's box is its fill. `voids` are the rough openings in wall-local `u` (along the wall) and `v` (up), through every layer, sorted by `u_m[0]`, then ID.
- **`wall_framing`:** one oriented box per piece, with no key and no `primitive` field (D086). `section_through_wall_m` lies along its wall's `outward_xy`, and `section_in_plane_m` in the wall's plane, perpendicular to the axis. In-plane is the section's `actual_width_m` and through-wall its `actual_depth_m`, reversed for a header (D076).

## 7. `timber_schedule` payload

`generator_id`: `schedule-vs01`. `generator_version`: `3` (version 2: [ART-002](../implementation/tasks/ART-002.md) §6; version 3 adds each aggregate's `material_name` and `volume_m3`, [ENV-001](../implementation/tasks/ENV-001.md) §5, [D165](../product/decisions/D165-vs04-volumes-on-the-schedules.md)).

```json
{
  "units": { "length": "m", "count": "1" },
  "length_basis": "reference_axis",
  "assumptions": [
    { "code": "REFERENCE_AXIS_LENGTH", "message": "Lengths are reference-axis distances, not fabrication cut lengths." },
    { "code": "CONNECTIONS_REPRESENTATIONAL", "message": "Connections are listed by type and count only. Types are representational: no capacity, sizes, fasteners, or machining." },
    { "code": "UNCLASSED_JOINTS_NOT_COUNTED", "message": "Joints without a junction class, such as post splices and sill joints at grid stations, are not counted." }
  ],
  "members": [
    {
      "member_id": "…",
      "generation_key": "frame/axis-x/y0/x0-x1/plane-L1/beam",
      "role": "BEAM",
      "nominal_section": "8x12",
      "section_id": "…",
      "material_id": "…",
      "species": "eastern-white-pine",
      "grade": null,
      "length_m": 3.6576,
      "quantity": 1
    }
  ],
  "aggregates": [
    { "role": "BEAM", "nominal_section": "8x12", "count": 34, "total_length_m": 124.3584, "material_name": "Eastern white pine", "volume_m3": 7.7021 }
  ],
  "connections": [
    {
      "connection_id": "…",
      "generation_key": "connection/brace/frame/axis-x/y0/x0-x1/plane-L1/beam/frame/axis-x/y0/x0-x1/plane-L1/brace/x0",
      "junction_class": "brace",
      "connection_type": "PEGGED_MORTISE_TENON",
      "member_ids": ["<receiving>", "<entering>"],
      "quantity": 1
    }
  ],
  "connection_aggregates": [
    { "junction_class": "brace", "connection_type": "PEGGED_MORTISE_TENON", "count": 136 }
  ],
  "connection_catalog": {
    "catalog_version": "vs02-connections-1",
    "types": [
      { "connection_type": "BRIDLE", "family": "traditional", "description": "Bridle joint. Representational only: no capacity, sizes, or fasteners." }
    ]
  }
}
```

Invariants for members:

- `members` sorted by `generation_key`. One row per semantic `TimberMember`. `quantity` is 1.
- `length_m` is the Euclidean length of `start_m`–`end_m`, computed as `sqrt(dx*dx + dy*dy + dz*dz)` with `d = end_m − start_m`, evaluated exactly as written in IEEE-754 doubles. Library `hypot`/`dist` functions are not used, because they can differ in the last bit across languages ([EST-001](../implementation/tasks/EST-001.md) §3, approved as §7 item 1). Compared with 1e-6 m.
- `sum(members.quantity)` equals inventory size; `aggregates.count` sums to the same; `aggregates.total_length_m` equals the sum of `length_m` within 1e-6 m × n.
- Exactly **one aggregate per role and section**; posts are never split by story. `count` and `total_length_m` are summed over the member rows in `generation_key` order ([EST-001](../implementation/tasks/EST-001.md) §3, approved as §7 item 2; closes C6).
- `aggregates` sorted by `role`, then `nominal_section`.
- **Since version 3** (D165): each aggregate's `material_name`, and its `volume_m3`, the sum over its members in `generation_key` order of `actual_width_m × actual_depth_m × length_m`, evaluated as written. Every member of an aggregate has one material in schema version 3; a schedule that finds two is `FAILED` (`DERIVATION_FAILED`) rather than guessing. Reference House 001 v3: 20.012929284061514 m³ of frame timber.
- Same snapshot + same `generator_version` yields the same IDs, keys, roles, sections, and lengths (numeric tolerance 1e-6 m).

Connections (ART-002 §6.1–6.3; [D054](../product/decisions/D054-vs02-connection-catalog.md), [D059](../product/decisions/D059-vs02-junction-rules-connection-type-command.md)):

- **`connections`:** one row per `Connection`, sorted by `generation_key`. `member_ids` is the record's `[receiving, entering]` pair. There is **no location**: positions belong to the views, so a change that only moves the frame leaves the connection rows unchanged. `quantity` is 1.
- **`connection_aggregates`:** one row per (`junction_class`, `connection_type`) pair with at least one connection, with its `count`, sorted by class, then type. Zero rows are omitted. A class has one type at a time, so a class's count is its row, and a type's count is the sum of its rows. The counts sum to the number of connection rows and of `Connection` records, and each class's count equals CONN-001 §6's formula.
- **`connection_catalog`:** the catalog version and, for exactly the types in `connection_aggregates`, sorted by type, each type's `family` (`traditional` or `engineered`) and `description`. Every description says the type is representational only.

| Type | Family | Description |
|---|---|---|
| `PEGGED_MORTISE_TENON` | `traditional` | Pegged mortise and tenon. Representational only: no capacity, sizes, or fasteners. |
| `BRIDLE` | `traditional` | Bridle joint. Representational only: no capacity, sizes, or fasteners. |
| `HOUSED_DOVETAIL` | `traditional` | Housed dovetail. Representational only: no capacity, sizes, or fasteners. |
| `STEEL_KNIFE_PLATE` | `engineered` | Concealed steel knife plate with dowels. Representational only: no capacity, sizes, or fasteners. |
| `JOIST_HANGER` | `engineered` | Joist hanger. Representational only: no capacity, sizes, or fasteners. |

- **`assumptions`:** exactly the three lines above, in that order. `UNCLASSED_JOINTS_NOT_COUNTED` is the line D059 requires: post splices and sill joints are not counted.

Reference House 001 v2 expected aggregates ([D053](../product/decisions/D053-reference-house-001-v2-design-intent.md); compared within 1e-6 m × n):

| Role | Section | Count | Total (m) |
|---|---|---|---|
| `BEAM` | 8×12 | 34 | 124.3584 (34 × 3.6576) |
| `FLOOR_JOIST` | 4×8 | 30 | 109.728 (30 × 3.6576) |
| `KNEE_BRACE` | 4×6 | 68 | 87.934668 (68 × 0.9144 √2) |
| `POST` | 8×8 | 24 | 69.4944 (12 × 3.048 on Level 0 + 12 × 2.7432 on Level 1; informational breakdown, not separate rows) |
| `PRINCIPAL_RAFTER` | 8×10 | 8 | 36.576 (8 × 4.572) |
| `PURLIN` | 6×8 | 12 | 43.8912 (12 × 3.6576) |
| `SILL` | 8×8 | 17 | 62.1792 (17 × 3.6576) |

And connection aggregates, with the default types:

| `junction_class` | `connection_type` | `count` |
|---|---|---|
| `brace` | `PEGGED_MORTISE_TENON` | 136 |
| `joist-beam` | `HOUSED_DOVETAIL` | 60 |
| `post-beam` | `PEGGED_MORTISE_TENON` | 68 |
| `post-sill` | `PEGGED_MORTISE_TENON` | 12 |
| `purlin-rafter` | `PEGGED_MORTISE_TENON` | 24 |
| `rafter-foot` | `PEGGED_MORTISE_TENON` | 8 |
| `rafter-peak` | `BRIDLE` | 4 |

## 7A. `assembly_schedule` payload (VS-02b)

`generator_id`: `assembly-schedule-vs02b`. `generator_version`: `2` (version 2 adds each framing aggregate's `material_name` and `volume_m3`, [ENV-001](../implementation/tasks/ENV-001.md) §5). Owner: `assemblies` ([D070](../product/decisions/D070-vs02b-quantities-and-outputs.md), [D071](../product/decisions/D071-vs02b-thermal-moisture-values.md)). The full contract, with an example, the reference house figures, and the numeric rules, is [ART-003](../implementation/tasks/ART-003.md) §4; in brief:

- **Units:** `{length: m, area: m2, volume: m3, count: 1, thermal_transmittance: W/(m2.K), thermal_resistance: m2.K/W, heat_flow: W/K}`, and `quantity_basis: "reference"`.
- **`walls`** (by key): `level_id`, `level_index`, `elevation_side`, the definition, `length_m`, `height_m`, gross, opening, and net areas, `framing_face_area_m2`, `framing_fraction`, and the parallel-path `u_value_w_m2_k`, `r_value_m2_k_w`, `ua_w_k` (or `null`).
- **`openings`** (by wall key, then ID): kind, wall, rough-opening `width_m` and `height_m`, `area_m2`, and `has_jacks` (from the generated pieces). No position.
- **`wall_framing`** (by key): one row per piece, shaped like the timber schedule's member rows plus `wall_id` and `opening_id`. Reference-axis lengths, no position.
- **Face areas:** a piece's face is its in-plane dimension times its axis. Per wall, faces are summed in key order, less each girt-to-vertical-piece overlap, so crossings count once (ASM-001 §5.6).
- **`definitions`:** only those used by a wall, with the installation note, unverified climate details, layers (declared values as stored, with provenance), and framing parameters.
- **Aggregates:** `definition_aggregates`, `layer_aggregates` (non-framing layers at net area; the framing layer's fill net of framing, [D082](../product/decisions/D082-vs02b-framing-layer-fill-quantity.md); volume = area × thickness), `framing_aggregates` (count and length per kind and section; since version 2 also `material_name` and `volume_m3`, summed in piece row order as the timber schedule's, and `FAILED` on two materials in one aggregate, D165), `opening_aggregates`, and `totals`.
- **`assumptions`**, in order: `WALLS_ONLY`, `REFERENCE_AREA`, `REFERENCE_AXIS_LENGTH`, `FILL_NET_OF_FRAMING`, `NO_PLATES_OR_NOTCHES`, `FASTENINGS_NOT_COUNTED`, `JACK_THRESHOLD_DECLARED`, `OPENINGS_ARE_VOIDS`, `FIT_TO_AXES_ONLY` (worded in ART-003 §4.7).
- **`thermal`** (`parallel-path-1`): layer resistances from a declared conductivity or resistance; `R_fill` and `R_framing` summed exterior to interior, with **no surface air films** ([D084](../product/decisions/D084-vs02b-no-surface-air-films.md)); per wall `U = f / R_framing + (1 − f) / R_fill`; per definition the center-of-cavity and framing-path values and area-weighted figures, and the same for all walls. A figure is `null` unless every input it uses is known, with `missing_inputs` naming the definition, layer, and fields. `method.notes` carry D071's labels.
- **Envelope warning:** every envelope carries `CLIMATE_DETAILS_UNVERIFIED` after `PRELIMINARY_UNVERIFIED`.
- **Reference House 001 v3:** 20 walls, 20 openings, 79 buck pieces (246 with stud infill; framing volume 1.5932650715280006 m³, 2.4634611859710005 m³ with stud infill); 187.29252864 m² (2,016 sf) net; framing fraction 1.86% overall with straw bale (10.76% with stud infill); every figure but `f` is `null`.

## 8A. `structural_checks` payload (VS-04)

`generator_id`: `structural-checks-vs04`. `generator_version`: `1`. Owner: `analysis`. Method, loads, checks, tables, and wording: [analysis.md](analysis.md) §3–§7; the contract, with hand calculations: [ANL-001](../implementation/tasks/ANL-001.md). SI (kN, m, kPa, MPa, kN·m; D026), published values kept beside them (psf, psi). The Pydantic model is `StructuralChecksPayload` (`analysis/payload.py`).

- **`units`:** `{force: kN, length: m, pressure: kPa, stress: MPa, moment: kN·m}`. **`assurance`:** `"automated-preliminary"`.
- **`summary`:** `members`, `checked`, `within_estimated_loads`, `over_capacity`, `not_checked`, `missing_information`, `connections_not_checked`, and `text` (no verdict for the house).
- **`members`** (every member, by `generation_key`): `member_id`, `generation_key`, `role`, `result`, and only what applies: `reason` (not checked), `missing` (missing information), `advice` (over capacity), `governing` (`check`, `combination`, `snow_case`, `ratio`) and `calculation` (checked), or `inputs` (every other member but a sill: its `length_m`, `b_m`, `d_m`, and `tributary_width_m`, so that any change to what the checks read of it changes the payload, also while its result stays "Missing information": D061's exactness). Keys that do not apply are absent, not null.
- **`calculations`** (in order of first use): the detail of checked members, shared by members whose calculations are identical (the 30 joists of the reference house share one), which keeps the payload within D063's ceilings. Each: `span_m` (the axis length, a rafter's horizontal projection, a post's story height), `tributary_width_m` (floor and roof strips), `b_m`, `d_m`, `size_class`, `grade`, `grade_assumed`, `design_value_row` (an index into `basis.design_value_rows`), `factors` (CF where not 1.0, `Kcr`, and column-stability inputs: posts' `le_m` and `FcE_MPa`; rafters' `le1_m`, `le2_m`, and `FcE2_MPa`), `loads` (per type and snow case: `parts`, `uniform` [from_m, to_m, kN/m], `points` [x_m, kN], or `axial_kN`; rafters on the horizontal projection from the foot), and `checks`: the governing combination of each kind (`bending`, `shear`, `compression`, `bending_compression`, `tension_bending`, `deflection_live`, `deflection_total`) with `combination`, `snow_case`, `CD`, `demand` (forces, moments, deflections: `M_kNm`, `V_kN`, `P_kN`, `N_kN`, `H_kN`, `T_kN`, `deflection_m`), `capacity` (adjusted values: `Fb_adj_MPa`, `Fv_adj_MPa`, `Fc_adj_MPa`, `Ft_adj_MPa`, `CP`, `FcE1_MPa`, `limit_m`), and `ratio`. Stresses follow from the demands and `b_m` × `d_m`.
- **`not_checked`:** the topics not checked (§5.3 of ANL-001), each with `summary` and `detail`, always present.
- **`basis`:** `standards`, `method` (`anl-gravity-1`), `design` (`ASD`), `pitch_rad`, `eave_overhang_m`, `walls` (each Level 1 wall's length, height, layers' thicknesses by material, and framing volume by material: quantities that need no density), `site` (the derived values, never coordinates: the snow result's status, reason, standard, risk category, kPa, reported text, source, and `retrieved_on`; the elevation's status, reason, value, reported text, and source; null with no site), `snow` (Ce, Ct, Cs, pg, pf, ps, pm, the unbalanced parameters, the cases; null without a usable snow load), `live_loads`, `tables` (identities and sources), `design_value_rows` (the rows used, as published with citations, and in MPa), `factors` (those 1.0 for every member), and `dead_loads` (each density and build-up used, from the table or the design).
- **`assumptions`:** `{code, message}`, the lowest-grade label first when a grade was assumed.
- **Reference House 001 v3** at D142's test site with the test tables: 108 members checked (61 within estimated loads, 47 over capacity), 85 not checked, 312 connections; 123,404 canonical bytes (47% of D063's 256 KiB ceiling); D063's largest frame, 438,726 bytes (22% of 2 MB). The same house at 6/12, with two unbalanced cases, is 157,152 bytes (60%): `TEST-005` gates the named cases.

## 8B. `embodied_carbon` payload (VS-04)

`generator_id`: `carbon-vs04`. `generator_version`: `1`. Owner: `estimating`. The Pydantic model is `EmbodiedCarbonPayload` (`estimating/carbon.py`); the contract, with hand calculations, is [ENV-001](../implementation/tasks/ENV-001.md) ([D137](../product/decisions/D137-vs04-embodied-carbon.md), [D165](../product/decisions/D165-vs04-volumes-on-the-schedules.md)–[D168](../product/decisions/D168-vs04-real-carbon-factors-from-cited-public-sources.md)). Depends on `timber_schedule` and `assembly_schedule` (§2.5); either not `CURRENT` makes it `FAILED` with `UPSTREAM_NOT_CURRENT`.

- **The carbon table** (ENV-001 §6): `estimating/data/carbon.json` (real: only values a cited public source gives, D168; no ICE, EC3, or CLF dataset) and `test-carbon.json` (§6.3's test values), chosen by `HOMEDESIGN_ESTIMATING_TABLES` with the price table. Form: `{table, version, test_values, boundary: "A1-A3", region, source, as_of, note, materials, connections}`. A material row is keyed by the model's material name exactly, per `m3` or per `kg` with `density_kg_m3` (an integer above 0); a connection row by connection type, per `each`. `fossil` (A1–A3 emissions) and `biogenic` (carbon stored in the material) are each optional `{low_g, high_g}` in integer grams CO2e per unit, low ≤ high; a part a row omits is missing, never 0, and a stated 0 is a value. Every row cites `source`, `as_of`, and `region`, with `basis` for any conversion. A version identifies its rows exactly.
- **The carbon book** (ENV-001 §8, D167): the owner's factors, `{format: 1, as_of, source, materials: [{material, unit, density_kg_m3?, fossil?, biogenic?, source?, as_of?, note?}], connections: [{connection_type, unit, fossil?, biogenic?, source?, as_of?, note?}]}`. A row replaces only the parts it gives; `source` and `as_of` fall back to the book's. Validation (D035 stages): shape and types (blank text is `EMPTY_TEXT`); then `DUPLICATE_FACTOR_KEY` (a material or connection type named twice) and `FACTOR_UNIT_MISMATCH` (a material row not per `m3` or `kg`, a `kg` row without its density, a density on a row not per `kg`, a connection row not per `each`); then `OUT_OF_RANGE` (a negative factor, a low above its high, a density not above 0). Versions are append-only per project with a stable `carbon_book_id` (table `carbon_books`, migration `0008`); setting one is not a command and creates no revision. Rows naming nothing in the design give `CARBON_ROWS_UNUSED`.
- **Lines** (D166): the estimate's keys and order (§8.1), each naming its material: `timber` and `wallframing` lines with the aggregate's `volume_m3`, `assembly` lines with the layer's (`quantity_unit` `m3`), `connection` lines with the type's count (`each`). Each line has a `fossil` and a `stored` part: `known`, with `from` (`override` or `table`), `unit`, `density_kg_m3` and `mass_kg` (density × volume, a double) when per `kg`, the factor's `low_g` and `high_g`, the amounts `low_kg` and `high_kg`, `source`, `as_of`, and `region` (the table row's; null for the owner's factors); or `missing`, every other field null.
- **Amounts:** whole kilograms CO2e, exactly `factor_g × [density ×] quantity / 1000` from the stored double, rounded once, half-even; low on low, high on high.
- **Summaries:** `materials` (by name: `volume_m3`, `line_keys`, the factor once, and the sums of its lines' amounts) and `connections` (by type: `count` and its parts). `subtotals`: `frame` (`timber.` lines), `walls` (`assembly.` and `wallframing.`), `connections`; each part `complete` with sums, or `missing` with nulls.
- **Gating:** `coverage` (fossil) is `none` when no line has a fossil factor (envelope `UNAVAILABLE`), `partial` when some lack one (`CURRENT`), `complete` otherwise; `totals` (`{low_kg, high_kg}`) only when complete. `stored` is `{coverage, total}`, gated the same way on its own. No partial sum, and no field anywhere is fossil minus stored: stored carbon is never subtracted, added, or netted (D137). `missing` lists each missing factor once, `{key: "material:<name>" | "connection:<TYPE>", part: "fossil" | "stored", text}`, materials then connection types in the summaries' order, fossil before stored.
- **Boundary and label:** `boundary` (`A1-A3`, "Materials' manufacture (A1–A3, cradle to gate)", and the stages not included), `scope` ("Frame and walls only: not the carbon of a whole house", with the estimate's list), `not_computed` (operational energy, lifecycle cost, waste, durability), `carbon_table` (identity, region, source, date), `carbon_book` (or null), and `assumptions`: `FRAME_AND_WALLS_ONLY`, `A1_A3_ONLY`, `STORED_CARBON_NOT_SUBTRACTED`, `REFERENCE_AXIS_VOLUMES`, `LAYER_VOLUMES`, then the timber schedule's and the assembly schedule's.
- **Reference House 001 v3** with the test table: 16 lines (5 materials, 3 connection types), 5,380–10,358 kg fossil and 25,209–29,050 kg stored; 21 lines with stud infill (ENV-001 §13). With the real table, the frame's lines are known and the walls and connections partly missing (ENV-001 §20).

## 8. `preliminary_estimate` payload

`generator_id`: `estimate-vs01`. `generator_version`: `4` (version 2: [ART-002](../implementation/tasks/ART-002.md) §7; version 3 adds the wall lines, §8.3; version 4 is FR-08's cost by category, [EST-002](../implementation/tasks/EST-002.md), [D136](../product/decisions/D136-vs04-cost-by-category.md)). Owner: `estimating`. The Pydantic model is `PreliminaryEstimatePayload` (`estimating/estimate.py`).

The estimate prices the frame and walls: each line's **material** and **labor** as low–high ranges, from the owner's overrides (the project's price book, §8.2), else the system's **price table**, else "Missing information"; three **allowances**; a **contingency** on the subtotal; FR-08's six **categories**; and a total range only when nothing is missing. No `CostDataset` entity: prices live outside the semantic snapshot (the table in the repository, the overrides in project configuration).

### 8.0 The price table ([EST-002](../implementation/tasks/EST-002.md) §6; [D135](../product/decisions/D135-vs04-system-supplied-prices-and-factors.md), [D163](../product/decisions/D163-vs04-one-stated-price-region.md), [D164](../product/decisions/D164-vs04-real-prices-from-cited-public-sources.md))

- **Files:** `estimating/data/prices.json` (real) and `test-prices.json` (test, `"source": "Test values, not real data"`, `"region": "Test region"`). **`HOMEDESIGN_ESTIMATING_TABLES`** (`real` by default; `test` in `scripts/dev.sh`, the end-to-end server, CI, and the tests) chooses one; an invalid value refuses to start.
- **Form:** `{table, version, test_values, currency: "USD", region, source, as_of, note, rows, allowances, contingency}`. A row is `{key, unit, material?, labor?, source, as_of, region, basis?, note?}`, keyed by the line keys exactly (no fallback by family or section); `material` and `labor` are `{low_minor, high_minor}` in USD cents per unit of the key's family, integers, low ≤ high; `labor` may be `"included"`; a part a row omits is missing, never 0. An allowance row is `{category, low_minor, high_minor, source, as_of, region}`; the contingency `{low_bp, high_bp, source, as_of, region}` in basis points (1000 = 10%), 0–10000. Every row cites its source, date, and region. A table's `version` identifies its rows exactly.
- **The real table** holds only cited public figures (D164): material rows from suppliers' posted prices with every conversion stated in `basis`, a contingency from GSA's P-120, no labor rows, no allowances; a key with no source has no row. The test table covers both wall assemblies and all five connection types, with site work and permits but no subcontractors row (EST-002 §6.3).

### 8.1 Lines, categories, and gating

- **Lines:** today's keys, quantities, kind-specific fields, and order (§8.3, below). Each line has `material` and `labor`, each a part `{status, from, unit_low_minor, unit_high_minor, low_minor, high_minor, source, as_of, region, reason}`: `priced` (`from` `override` or `table`, with its unit range, amount range, and its source, date, and region: an override row's, else the book's, with the book's geography as region; a table row's), `included` (labor in the material price, from either), `excluded` (labor, with the owner's reason: [D160](../product/decisions/D160-vs04-owner-builder-labor-excluded.md); a per-line labor override still wins), or `missing` (every other field null). `priced` is true when the material is priced and the labor priced, included, or excluded.
- **Categories** (always six, FR-08's order): `materials`, `labor`, `subcontractors`, `site_work`, `permits`, `contingency`, each `{category, status, low_minor, high_minor, reason, description, from, source, as_of, region, low_bp, high_bp}` with `status` `priced`, `excluded`, or `missing`. Materials and labor sum their lines' parts and are priced only when every line's part is (labor: priced, included, or excluded). With labor excluded, labor is `excluded` unless a line's labor override is priced, in which case it sums those lines. The three allowances are the owner's entry or exclusion, else the table's row, else missing, each with its plain-words `description` ([D159](../product/decisions/D159-vs04-allowances-for-the-frame-and-walls.md)). The contingency is the owner's rate, else the table's, applied to the subtotal of the five others (low on low, high on high) only when none of them is missing; otherwise it is missing, carrying its rate if known.
- **Gating** ([D136](../product/decisions/D136-vs04-cost-by-category.md), [D161](../product/decisions/D161-vs04-no-partial-cost-sum.md)):

| Condition | Envelope `status` | `coverage` | `totals` |
|---|---|---|---|
| No line part priced and no allowance priced | `UNAVAILABLE` | `none` | `null` |
| A category missing | `CURRENT` | `partial` | `null` |
| Every category priced or excluded | `CURRENT` | `complete` | `{low_minor, high_minor}`: the priced categories' sums |

  A partial estimate carries the complete categories' ranges, the lines' ranges, and `missing`, but **no sum across an incomplete set** (no "priced so far"). Unknown is never 0; an entered 0 is a price. Never invent prices; open question 6 (dataset licensing) stays open.
- **`missing`:** every missing item once, in order: each line's material, each line's labor, then the allowances, then the contingency, as `{category, key, part, text}` (for example `{"category": "labor", "key": "connection.BRIDLE", "part": "labor", "text": "Labor price for bridle joints"}`), for ALT-001's data readiness list and the browser.
- **Scope** ([D136](../product/decisions/D136-vs04-cost-by-category.md)): `scope: {label: "Frame and walls only: not the cost of a whole house", not_included: [foundation, roofing, floors (decking and finishes), windows and doors, plumbing, electrical, heating, finishes]}`, and the assumption `FRAME_AND_WALLS_ONLY` with the label's words first in `assumptions`, then the timber schedule's list, then the assembly schedule's. The region is stated beside the prices (`price_table.region`, and each part's `region`); the estimate reads nothing of the site (D163).
- **`price_table`:** `{table, version, test_values, region, source, as_of}`. **`price_book`:** `{price_book_id, price_book_version, format, as_of, source, geography}` (`format` 1 for a stored VS-01 book), or `null`. **`currency`:** `USD`.
- **Warnings**, after `PRELIMINARY_UNVERIFIED`: `COST_INPUTS_MISSING` (coverage `none` or `partial`), `PRICE_ROWS_UNUSED` (override rows matching no line), `TEST_VALUES` ("Test values, not real data: these prices say nothing about a real building's cost.", when the test table is in effect). The estimate never says "cheapest", "saving", or "guaranteed" about itself.

**Rounding** ([EST-001](../implementation/tasks/EST-001.md) §4, unchanged):

- **Line amounts:** each end of each part is `amount_minor(unit_minor, quantity_value)`: the integer price times the double's exact binary value in decimal arithmetic, rounded once, **round-half-even**. For a connection line the quantity is an integer count, so the product is exact.
- **Contingency:** `subtotal × bp / 10000`, exact in integers, rounded once, half-even.
- **Totals:** sums of the rounded amounts, so they always equal the visible categories.
- **Reproducible:** the same result in any language with exact decimal or big-integer arithmetic; never binary floating-point rounding.

Line items are discriminated by `kind` ([D060](../product/decisions/D060-vs02-artifact-payloads.md); ART-002 §7.1):

- **`timber`:** one line per schedule aggregate, `key` `timber.<ROLE>.<nominal_section>`, with `role` and `nominal_section`, and the aggregate's `total_length_m` as `quantity_value` in `m`.
- **`connection`:** one line per connection type with a non-zero count ([D054](../product/decisions/D054-vs02-connection-catalog.md)), `key` `connection.<TYPE>`, with `connection_type`; `quantity_value` is the integer sum of that type's counts, `quantity_unit` `each`.

Abridged for Reference House 001 v3 on the test table with subcontractors excluded (EST-002 §15.1 case B; 16 lines):

```json
{
  "scope": {"label": "Frame and walls only: not the cost of a whole house", "not_included": ["foundation", "…"]},
  "coverage": "complete", "currency": "USD",
  "price_table": {"table": "test-prices", "version": "1", "test_values": true, "region": "Test region", "source": "Test values, not real data", "as_of": "2026-12-10"},
  "price_book": {"price_book_id": "…", "price_book_version": 1, "format": 2, "as_of": "2026-12-01", "source": "…", "geography": "…"},
  "line_items": [
    {"kind": "timber", "key": "timber.BEAM.8x12", "role": "BEAM", "nominal_section": "8x12", "quantity_value": 124.35840000000005, "quantity_unit": "m",
     "material": {"status": "priced", "from": "table", "unit_low_minor": 20000, "unit_high_minor": 30000, "low_minor": 2487168, "high_minor": 3730752,
                  "source": "Test values, not real data", "as_of": "2026-12-10", "region": "Test region", "reason": null},
     "labor": {"status": "priced", "from": "table", "unit_low_minor": 5000, "unit_high_minor": 10000, "low_minor": 621792, "high_minor": 1243584, "…": "…"},
     "priced": true}
  ],
  "categories": [
    {"category": "materials", "status": "priced", "low_minor": 6620650, "high_minor": 10035957, "…": "…"},
    {"category": "subcontractors", "status": "excluded", "reason": "owner-builder", "description": "Trade work on the frame and walls …", "…": "…"},
    {"category": "contingency", "status": "priced", "low_bp": 1000, "high_bp": 2000, "from": "table", "low_minor": 1632341, "high_minor": 5880296, "…": "…"}
  ],
  "totals": {"low_minor": 17955753, "high_minor": 35281778},
  "missing": [],
  "assumptions": [{"code": "FRAME_AND_WALLS_ONLY", "message": "Frame and walls only: not the cost of a whole house"}, "… the schedules' lists, copied"]
}
```

- **Ordering:** line items are sorted by `key` in code-unit order (assembly, connection, timber, wallframing).
- **Same revision:** quantities come from the schedules of the **same** `source_revision_id`; either schedule not `CURRENT` makes the estimate `FAILED` with `UPSTREAM_NOT_CURRENT`.
- **Large amounts:** an amount outside ±(2⁵³ − 1) fails the payload's validation, and the estimate is `FAILED` with `DERIVATION_FAILED`.
- **Reference House 001 v3:** 16 lines with straw bale, 21 with stud infill; EST-002 §15 gives every figure on the test table.

### 8.2 Price book: the owner's overrides

From [EST-001](../implementation/tasks/EST-001.md) §5 and [EST-002](../implementation/tasks/EST-002.md) §7.3 (D136: the price book is the project's overrides):

- **Shape (`format` 2):** `{format: 2, currency: "USD", as_of, source, geography, rows, allowances, contingency, labor_excluded}`. A row is `{key, unit, material?, labor?, source?, as_of?, note?}`: `material` and `labor` each optional `{low_minor, high_minor}` (a point price is a range of zero width), `labor` may be `"included"`; a row replaces only the parts it gives, and its `source` and `as_of` fall back to the book's. `allowances` has `subcontractors`, `site_work`, and `permits`, each absent or null (the table's row applies), an entered `{low_minor, high_minor, source?}`, or `{"excluded": "<reason>"}`. `contingency` is null or `{low_bp, high_bp, source?}`. `labor_excluded` is null or `{"reason": "…"}` ([D160](../product/decisions/D160-vs04-owner-builder-labor-excluded.md)).
- **Units** ([ART-002](../implementation/tasks/ART-002.md) §7.3, ART-003 §7.2): `unit` is `m`, `each`, or `m2`; `timber.` and `wallframing.` keys need `m`, `connection.` keys `each`, `assembly.` keys `m2`. A mismatch is `PRICE_UNIT_MISMATCH` at `rows[k].unit`, with `related_paths` `["rows[k].key"]`. Keys of other families take any unit, and are unused.
- **Validation** (D035 stages, codes and paths relative to the book): shape and type first, including `format` 2 and `USD` (a blank exclusion or labor-exclusion reason is `EMPTY_TEXT`); then `DUPLICATE_PRICE_KEY` and `PRICE_UNIT_MISMATCH` (stage 2, reported together); then `OUT_OF_RANGE` for a negative amount, a low above its high (with the high as related path), or a contingency above 10000 basis points.
- **Stored VS-01 books** (`{currency, as_of, source, geography, rows: [{key, unit, unit_price_minor}]}`, no `format`; `LegacyPriceBook` in the schemas) are never rewritten. Each row is read as a material price of zero width, `from: "override"`, with the book's source and date, and the labor from the table ([D162](../product/decisions/D162-vs04-vs01-price-books-as-material-prices.md)). `PUT` accepts only `format` 2; `GET` returns the stored version as stored.
- **Versions:** books are versioned per project and append-only, with a stable `price_book_id`; clearing a book is not supported. Storage is EST-001's `price_books` table (migration `0003`), unchanged.
- **Outside the model:** setting a book is not a model command and creates no revision. It makes only the head's `preliminary_estimate` `STALE`, recomputed on read; so do switching `HOMEDESIGN_ESTIMATING_TABLES` and a new table version (§2.3).
- **Unused rows:** rows whose key matches no line item are ignored and listed in `PRICE_ROWS_UNUSED`, not rejected (a `connection.` row for a type with no connections, the other assembly's rows).

### 8.3 VS-02b: wall lines ([ART-003](../implementation/tasks/ART-003.md) §7)

Since generator version `3`:

- **`assembly` lines:** one per `layer_aggregates` row of the assembly schedule, fill included (D082), key `assembly.<label>.<layer>`, with `assembly_label`, `layer`, `layer_function`, `material_name`, and the area as `quantity_value` in `m2`.
- **`wallframing` lines:** one per `framing_aggregates` row, key `wallframing.<piece_kind>.<nominal_section>`, with `piece_kind`, `nominal_section`, `count`, and the total length as `quantity_value` in `m`.
- **Inputs:** the estimate depends on `timber_schedule` and `assembly_schedule`. Openings are not priced (D070).

## 9. HTTP details

| Request | Behavior |
|---|---|
| `GET …/artifacts?revision_id=` | Manifest of all five types (§1, §3) |
| `GET …/artifacts/{type}?revision_id=` | Envelope + payload when `CURRENT` or `UNAVAILABLE` |
| Unknown `{type}` | 404 |
| Unknown revision | 404 |
| Derivation in flight | 202 + envelope, `payload` omitted |

Do not return another revision’s payload with `status: CURRENT` for a newer head.

## 10. Acceptance tests (additions to VS-01)

These hold against Reference House 001 v2 (AC2-05), with its counts:

1. Reference House 001 manifest lists exactly `plan2d`, `mesh3d`, `timber_schedule`, `preliminary_estimate`.
2. Plan width/depth `value_m` and mesh envelope footprint match the semantic footprint within 1e-6 m.
3. Plan member IDs, mesh `members`, and schedule `members` are the same 193 IDs as the snapshot inventory.
4. Schedule aggregates match §7; estimate with default (no book) is `UNAVAILABLE`, `grand_total_minor` null, not `0`.
5. After `SetFootprintDimensions`, artifacts for the old head are not served as `CURRENT` for the new head; new plan/mesh/schedule fingerprints differ.
6. 2D and 3D clients refuse to composite views with mismatched `source_revision_id`.
7. Every `CURRENT` envelope has `suitability: "preliminary"` and `claims.structurally_verified === false`.
8. Estimate `line_items` quantities match schedule aggregates for the same revision: timber lines the role and section totals, connection lines the per-type sums of `connection_aggregates`.

Version 2 reconciliation ([ART-002](../implementation/tasks/ART-002.md) §13; checked after every step of the integration suite). These are VS-02 checks, traced as `ART2-1` to `ART2-3` in [vs-02-traceability.md](../implementation/acceptance-tests/vs-02-traceability.md) (TEST-002), not rows of the VS-01 matrix:

- Plan markers, mesh markers, and schedule connection rows are exactly the snapshot's 312 connections, with their IDs, keys, classes, and types. Mesh `location_m` is bit-identical to the record's, plan `xy_m` is its projection, and each plan marker is on its entering member's plane.
- `connection_aggregates` counts sum to the number of connection rows and of `Connection` records, and each class's count equals CONN-001 §6's formula.
- The estimate's `assumptions` equal its schedule's, and no payload carries a capacity, size, or fastener field.

VS-02b reconciliation ([ART-003](../implementation/tasks/ART-003.md) §11, §13; checked after every step of the integration suite by `check_walls` in `tests/integration/invariants.py`). These are VS-02b checks, traced as `ART2b-1` to `ART2b-5` in [vs-02b-traceability.md](../implementation/acceptance-tests/vs-02b-traceability.md) ([TEST-003](../implementation/tasks/TEST-003.md) §5.3):

- The plan's, mesh's, and assembly schedule's walls, openings, and wall framing pieces are exactly the snapshot's, by ID, and each wall and piece is on its level's plane, with each mesh box's axis its record's.
- Each wall's length, opening area, and net area follow its records; the totals, per-layer areas (the framing layer's fill net of framing, D082), volumes, and framing aggregates reconcile with the rows; and `has_jacks` agrees with the pieces.
- The estimate's assembly and wall framing lines equal the assembly schedule's aggregates, with counts beside lengths, and its assumptions are the timber schedule's followed by the assembly schedule's.
- The assembly schedule's envelope carries `CLIMATE_DETAILS_UNVERIFIED`.
- The four wall commands impact exactly the artifacts whose payloads they change, and never `timber_schedule` (ART-003 §8.3, as measured).

## 11. Out of scope

glTF/IFC/DXF download, triangle buffers as the interchange format, cost databases, embodied carbon beyond §8B's A1–A3 of the frame and walls, drawing sheets, dimension styles, and kernel B-rep. Changing those requires a new document; it does not silently extend these DTOs.
