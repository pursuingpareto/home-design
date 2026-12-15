# Frontend

Browser client for VS-01 to VS-04 ([UI-001](../docs/implementation/tasks/UI-001.md), with editors from [UI-002](../docs/implementation/tasks/UI-002.md), the complete frame and connections from [UI-003](../docs/implementation/tasks/UI-003.md), walls, openings, wall framing, and the assembly schedule from [UI-004](../docs/implementation/tasks/UI-004.md), AI proposals from [UI-005](../docs/implementation/tasks/UI-005.md), and the site, structural checks, cost, and carbon from [UI-006](../docs/implementation/tasks/UI-006.md)): React 18, TypeScript (strict), and Vite, with plain Three.js for the 3D view and SVG for the 2D plan ([overview.md](../docs/architecture/overview.md)). It holds no building rules: it sends typed commands to the API and renders the derived artifacts exactly as served (D028).

## Setup

Requires Node 22 or later.

```bash
cd frontend
npm ci
npx playwright install chromium   # once, for the end-to-end tests
```

## Running locally

The simplest way, from the repository root, starts the API and this dev server together:

```bash
scripts/dev.sh            # or: scripts/dev.sh --memory   (no database)
```

To run the pieces separately, start the API (see [backend/README.md](../backend/README.md)), then the dev server:

```bash
npm run dev
```

Open http://localhost:5173 and sign in with a token from `HOMEDESIGN_DEV_TOKENS`.

- **Proxy:** Vite proxies `/api` to `http://127.0.0.1:8000`, so the browser makes same-origin requests and needs no CORS. Set `HOMEDESIGN_API_URL` to point elsewhere. Its `timeout` and `proxyTimeout` are set to 120 s, so a proposal request (up to 60 s, D095) passes through by configuration (UI-005 §11).
- **Sign-in:** the token is kept in `sessionStorage` and is cleared when the tab closes. It is sent only as `Authorization: Bearer` (D050).
- **Repository launch configuration:** [`.claude/launch.json`](../.claude/launch.json) runs `scripts/dev.sh --memory` (token `dev-token`). It is for local use only.

## Commands

```bash
npm run dev            # dev server with the /api proxy
npm test               # Vitest unit and component tests (jsdom)
npm run e2e            # Playwright: starts uvicorn (in-memory store) and Vite, then runs e2e/
npm run typecheck      # tsc --noEmit over src, tests, and e2e
npm run build          # type-check and production build into dist/
npm run generate:api   # regenerate src/api/schema.d.ts (from openapi.v1.json) and src/api/connectionCatalog.ts (from connection-catalog.json)
npm run check:api      # fail if either generated file is stale
```

The component tests render payloads captured from the real backend in `tests/fixtures/reference-house-001.json`, including five previews (a width change, eave braces off, `joist-beam` → `JOIST_HANGER`, `SetWallAssembly` to stud infill, and re-identifying grid line `y1`), the five envelopes after the stud infill commit, the AI's status in its three shapes, proposal records for every scripted outcome (from the scripted engine with fixed request keys, so their IDs are fixed), their list, four `ApplyProposal` previews, the stud infill proposal's candidate views, the history after approving it (UI-005 §14), a **test-only** assembly schedule with declared values on every layer (built by the backend's builder; no project carries them), and UI-006's captures (§16): the site lookup's status with the stand-ins and with nothing configured, set-site replies (the test site, a case study, Alaska, a service failure, not configured), the checks with the test analysis tables (no site, the test site, Alaska), carbon complete, partial, unavailable, and with a book, a full `format` 2 price book and a carbon book with the estimate and carbon they give, and the 422 and 429 bodies the routes return. Regenerate them with `uv run python -m homedesign.api.ui_fixtures` in `backend/`; the backend suite fails when they are stale.

## Layout

| Path | Contents |
|---|---|
| `src/api/` | Generated `schema.d.ts` and `connectionCatalog.ts` (committed; the D054 catalog exported by the backend, D062), type names, and the typed client (openapi-fetch) with `ApiError` |
| `src/display/` | `labels.ts`, the one module of display labels (artifacts, roles, junction classes, connection types, UI-003 §8.3; assembly families, layer functions, opening kinds, sides, framing groups, and wall and opening labels, UI-004 §12), and `palette.ts`, one color per role, connection type, layer function, and framing group, the wall band, and the opening outline (UI-003 §4, UI-004 §12) |
| `src/units/` | Exact length and money input: imperial through 1/64-inch steps, cents via BigInt, half-even rounding; area and volume display; `thermal.ts`, the display conversion of thermal figures (D089); `loads.ts` (forces, line loads, pressures, stresses, moments, deflections) and `carbon.ts` (tonnes, kilograms, factors per unit), UI-006 §10 |
| `src/views/` | `pairViews` (the only path to rendering 2D and 3D together), `Plan2dView` (SVG), `Mesh3dView` and `meshScene` (Three.js), `markers` (one glyph per distinct connection position, D062), `walls` (band corners, framing marks, the framing box rule, void tessellation, and the joins the views are given), `Legend`, and `highlight` (what the views draw as selected and report as picked) |
| `src/workspace/` | Revision data, the selection (a member, a set of members, a set of connections, a wall, an opening, or a set of wall framing pieces; UI-003 §6, UI-004 §7, D176), the command flow (preview → confirm, or apply for routine commands), the impact dialog, panels (including the schedule's connection tables), `AssemblySchedulePanel`, and `wallLabels` (wall, opening, and path labels) |
| `src/proposals/` | The "Ask the AI" panel (UI-005): `ProposalPanel`, `RequestBox` (the disclosure, request keys, waiting, and the create route's errors), `ProposalCard` (the card and its inline review), `steps.ts` (`describeStep`, the status words, and details with their step numbers), `useProposals` (the AI's status, the list, the open record, threads, and the base revision's labels), and `useProposalReview` (the `ApplyProposal` review through a second command flow, reject, and the candidate views) |
| `src/workspace/editors/` | The tabbed editors: Footprint · Stories · Roof · Grid · Frame · Sections · Connections · Walls (UI-002; Frame and Connections from UI-003; Walls from UI-004, D087) |
| `src/site/` | The site (UI-006 §5): `SitePanel` (states in words, Show location, Change, Remove, Try again), `SiteDialog` (the disclosure, Show the map, the place search, typed coordinates, Use this spot and its errors), `LeafletMap` (Leaflet 1.9.4, loaded only when the map is shown), `mapView` (the map's props: a pin in, a pick out), `mapConfig` (the `VITE_*` settings), `placeSearch` (on submit, cached, at most 1 request per second), `siteText` (the words and the disclosure), and `leaflet.d.ts` (the few declarations used) |
| `src/estimates/` | The results in the side column and the members table (UI-006 §6–§9): `StructureSummary`, `ChecksTable` (full width), `CostSummary`, `CarbonSummary`, `PriceEditor` (Your prices), `CarbonEditor` (Your carbon factors), `range` (From and an optional To, D175), `costParts`, and `words` (D134's four words, categories, money formats) |
| `src/details/` | The printable Details pages (UI-006 §6.3, §7.2, §8.2, §12): `DetailsPage` (route, header, notice, Print) with `ChecksDetails`, `CostDetails`, and `CarbonDetails`, also for an alternative at a version (UI-007 §7.5); `ReadinessPage`, What's missing (UI-007 §10, D181) |
| `src/alternatives/` | Alternatives, the comparison, and targets (UI-007): `AlternativesPanel`, `useAlternatives`, `AlternativeWorkspace` (the workspace on an alternative's route, D178), `useAlternativeFlow` (the editors' `Flow` on an alternative), `useChoose` and `ChooseDialog` (`ApplyAlternative`), `ComparisonPage` (D177, D179), `TargetsEditor`, and `words.ts`, the one module of their words |
| `src/auth/`, `src/projects/`, `src/app/` | Sign-in, the project list, routing, preferences, and the app shell |
| `tests/` | Vitest tests, the fixture, and an in-memory HTTP fake that drives the real client |
| `e2e/` | `alternatives.spec.ts` for UI-007 (AC4-14: targets, ready-made alternatives, the comparison, editing, Show in views, choosing, recreating, undo, and reported timings); `site-and-estimates.spec.ts` for UI-006 (AC4-14; the map's tiles and search intercepted), and `estimates.ts`, the helpers for Your prices and the cost Details page; Playwright tests for AC-01, AC-02, AC-05 to AC-08, undo, conflicts, price books, access, and every editor; `connections.spec.ts` for UI-003 (markers, selection, the Frame and Connections tabs, and the dialog's impact); `walls.spec.ts` for ART-003's `m2` prices and UI-004 (walls and switches, the assembly switch, opening edits, fit rejections, removed openings, and reported timings); `proposals.spec.ts` for UI-005 (request, review, approve, undo, reject, invalid and follow-up, out of date, partial and no change, a reload, and reported timings) against the scripted engine |

## Views and selection (UI-003)

- **Roles:** each role has one color in the plan, the 3D view, and the schedule's swatches, and its own plan line weight. Knee braces are drawn after the beams, thinner and dashed. Each view has a legend of the roles (and connection types) present.
- **Connection markers:** one glyph per distinct position (exact coordinates, per plan plane and per 3D point), colored by type, or white with a dark ring when its connections have several types. A glyph for several connections shows their count. Glyph sizes are fixed symbols and mean nothing about a joint (AC2-07). In 3D, glyphs are drawn after the members without depth testing, and picked before them.
- **The "Connections" switch** above the views hides the markers in both. It is on by default and stored per browser (`homedesign.connections` in `localStorage`, `app/preferences.ts`). The schedule's connection tables are unaffected.
- **Selection:** a member, or a set of connections (a connection row, or every connection of a glyph). Selected connections highlight their glyphs and rows; their members get a second highlight color in both views and the member table, when the schedule is `CURRENT` for the views' revision. Picking the same thing again, clicking empty plan space, a plane change, or a commit clears it.
- **Test hooks:** plan glyphs carry `data-connection-ids`, `data-connection-count`, and `data-connection-type`; the plan figure reports `data-connection-count` and `data-glyph-count` for the markers drawn on the shown plane, and the 3D figure `data-member-count`, `data-connection-count` (as served), and `data-glyph-count` (0 when hidden).

## Walls and openings (UI-004)

- **Plan:** on Level 0 and Level 1, each wall is a band of its served extents (`exterior_m` out and `interior_m` in, D083) with a gap at each rough opening, drawn under the members. Openings are outlined in their gaps after the members, unfilled, so a thin build-up's openings show over the sill and beam lines; a window has a line along the reference line, a door none. Wall framing is drawn after the members as fixed-size symbols (squares for vertical pieces, lines for horizontal ones), one mark per distinct position: a header and its rough sill, a buck head and its sill, and the two cripples of a position share a mark (D062's rule).
- **3D:** each wall is one opaque solid per layer, tessellated around its voids and colored by layer function; each void has a thin outline on the exterior face and an invisible pick surface. Wall framing is one box per piece (one `InstancedMesh` per framing group), oriented by the served rule: through-wall along the wall's `outward_xy`, in-plane perpendicular to the axis. Glyphs are still picked first; otherwise the nearest visible member, layer (its wall), opening, or piece.
- **The "Wall layers" and "Wall framing" switches** beside "Connections" hide the bands, openings, and layers, or the framing, in both views. Both are on by default and stored per browser (`homedesign.wallLayers`, `homedesign.wallFraming`). Turning one off clears a selection of what it hides. They change no schedule, estimate, or command (D066).
- **Joins:** wall and opening labels, piece kinds with their sections and keys, and layer materials come from the same revision's assembly schedule (D086), computed in the workspace and passed to the views; without a `CURRENT` schedule for the views' revision, tooltips show the kind or key alone and an opening's framing is not highlighted.
- **Selection:** a wall (band, layer, or row), an opening (mark, outline, or row; its framing pieces get the second highlight color), or wall framing pieces (mark, box, or row).
- **Walls tab** (D087): the assembly select with the chosen definition's build-up from the snapshot, previewed (`SetWallAssembly`); the openings grouped by wall, and a form for the current or a new opening, applied directly with Undo (`AddOpening`, `SetOpening`, `RemoveOpening`). Picking an opening anywhere makes it current there, and picking a wall makes it the wall for a new opening; the active tab does not change by itself.
- **Dialog:** wall and wall framing counts, family labels for the definition, labels for added and removed openings, and a warning block above Confirm that lists the openings an edit removes (D088). Paths into an opening, wall, or definition read as its label, with the raw path in the tooltip.
- **Assembly schedule panel:** the climate warning (from the envelope) and details, the definition's layers with declared values and provenance ("Not declared" when null), the thermal figures with the method's notes ("Not computed" when null, with the missing inputs listed once), walls, openings, the framing takeoff, layer quantities, pieces, and the assumptions. Thermal figures follow the units switch (D089: SI as served, or IT-Btu imperial units; vapor permeances stay SI).
- **Test hooks:** the plan figure reports `data-wall-count`, `data-opening-count`, `data-framing-count`, and `data-framing-mark-count` for the shown plane; the 3D figure `data-wall-count`, `data-opening-count`, and `data-framing-count` as served, and `data-wall-solid-count` and `data-framing-box-count` as drawn (0 when hidden). Bands carry `data-wall-id`, opening marks `data-opening-id` and `data-opening-kind`, framing marks `data-piece-ids` and `data-piece-kind`, and the schedule's rows the same IDs.

## Proposals (UI-005)

- **The panel** ("Ask the AI", D115) sits at the top of the side column, on the head only: the request box with the disclosure, the project's proposals newest first (the first page of 50, then **Show earlier**), and one open card below the list. Opening a card is a route, `#/projects/<id>/proposals/<pid>`, so the history's **Proposal** links, a reload, and Close (back to `#/projects/<id>`) all go through the hash.
- **Availability** comes from `GET /api/v1/ai`, read once per workspace load and again after a 503. With the AI off there is no request box, Follow up, or Ask again; the panel is hidden unless the project has proposals, which stay reviewable and approvable (D118). The disclosure names the provider and model as served (D096).
- **Asking:** Send (or Ctrl/⌘+Enter) posts `{request_key, request_text, follows_proposal_id}`. A key is minted per (text, follow-up) pair and kept until an answer is stored; network failures are retried with it (3 attempts in all), and Try again reuses it; editing the text or the follow-up drops it (D109). While waiting, the box is disabled and a status line counts seconds; the rest of the workspace stays usable (D119). The counter appears from 1,800 code points; the 2,000 bound (D105) is the server's.
- **The card:** the request, the status words, the AI's explanation in a box labeled "Written by the AI; not checked", the unsupported part as a notice, the steps in words (`describeStep`, with labels from the proposal's base revision, a step reference as "the section added in step 1", D101), repairs, the `no_change` reason or the `invalid` details with "Step {k+1}:" (D100), the review, the record's two warnings as served, and the actions. Everything the AI or the user wrote is rendered as text.
- **Review** (D116): an open card previews `ApplyProposal` at once and shows the impact through `ImpactContent`, the confirmation dialog's own content, with each step's classification. The review is a second instance of the editors' command flow (`useCommandFlow`, with proposal wording), so the token, the same `command_id` on retries, refreshed previews, and conflict reloads work as for the editors. Approve commits; Reject posts `{}`; Undo on an applied card previews `UndoToRevision` through the editors' dialog.
- **Before / After** (D117): while an open card is under review, the views show the candidate views loaded with the preview's `command_id`, under a banner with a Before / After switch; the plane, the switches, and the 3D camera are kept across the switch; picking is off and the selection is cleared; the candidate has no joins (D086). Closed proposals have **Show result** (a new `command_id`, Before from the base revision's stored views). Closing, approving, or rejecting returns the views to the head.
- **Out of date and threads:** Follow up is on a thread's latest entry; older entries link to it, and a card lists the thread's earlier entries. An out-of-date card's **Ask again** fills the box with the same text as a follow-up and sends nothing (D120).
- **History:** a revision made from a proposal reads "AI proposal: “{request}”" with a **Proposal** link. After any commit, the list and the open card are re-read; nothing is polled.
- **Test hooks:** the panel `data-testid="proposal-panel"` with `data-ai-available` and `data-ai-engine`; list entries and cards `data-proposal-id`, `data-outcome`, `data-status` (`""` for none), and `data-thread-position`; step lines `data-step-index` and, under review, `data-classification`; the review `data-testid="proposal-review"` with the impact's test IDs; the views section `data-candidate` (`after` or `before`); history entries `data-proposal-id`.

## Site, checks, cost, and carbon (UI-006)

- **Layout** (D174): the side column holds, after the editors and before the history, the **Site** panel and the **Structure**, **Cost**, and **Carbon** summaries. The members table (**Structural checks**) runs full width below the views, before the timber schedule. Each summary's **Details** link opens a printable page in a new tab at `#/projects/<id>[/revisions/<rev>]/details/{checks|cost|carbon}` (with `rel="opener"`, so the tab keeps the sign-in, which lives in `sessionStorage`).
- **The site:** the panel reads `GET …/site` and `GET /api/v1/site-lookup` once per load. **Set the site** opens a dialog on the disclosure (SITE-001 §11 with the providers' names from the status route, plus the map's and the search's sentence); **Show the map** loads Leaflet and the tiles, once per browser session per project (a flag in `sessionStorage`, never a coordinate). **Use this spot** sends the pin's coordinates unrounded and is never retried automatically (D145): a network failure offers **Check again**. Coordinates appear only in the dialog and under **Show location**; never in a URL, storage, or the console (§5.6).
- **Map settings** (D173), read at build time by `src/site/mapConfig.ts`; with none set, the map and search are off and the dialog offers typed coordinates only:

  | Setting | Meaning |
  |---|---|
  | `VITE_MAP_TILES_URL` | A tile URL template, for example `https://tile.openstreetmap.org/{z}/{x}/{y}.png` |
  | `VITE_MAP_ATTRIBUTION` | The attribution the provider requires, shown on the map and named in the disclosure |
  | `VITE_PLACE_SEARCH` | `nominatim`, or `none` |
  | `VITE_PLACE_SEARCH_URL` | The search endpoint, for example `https://nominatim.openstreetmap.org/search` |

  `scripts/dev.sh` sets OpenStreetMap and Nominatim for development only (their policies' limits are in its header). Production providers are chosen with hosting (open question 8). Leaflet's CSS is bundled from the package, never from a CDN.
- **Structure:** the server's summary text, D134's four counts, the `ANALYSIS_NOT_VERIFIED` notice always shown, and what is not checked. No member is colored by its result (D176): **Show them** selects every over-capacity member at once (a `members` selection) with a banner and **Clear**; a table row selects one member.
- **Cost and carbon:** the scope labels, the total or "Partial" with what is missing (never a partial sum, D161), the categories, and stored carbon beside the embodied total, never subtracted (D137). The per-line tables are on the Details pages.
- **Your prices** and **Your carbon factors** edit the whole `format` 2 price book and `format` 1 carbon book: each amount is **From** and an optional **To** (D175), money per the line's display unit, carbon in kg CO2e stored as grams. Parts the form does not show are kept. Saving re-reads only the estimate (or the carbon); no revision is created.
- **Units** (§10): loads in lb, lb/ft, psf, psi, lb·ft, and in, or kN, kN/m, kPa, MPa, kN·m, and mm; the Details pages show the SI value served beside the imperial one.
- **Test hooks:** `site-panel` (`data-site`, `data-snow-status`, `data-snow-reason`), `site-dialog` (`data-map`, `data-search`), `structure-summary`, `checks-table` (rows `data-member-id`, `data-result`), `cost-summary` (`data-coverage`), `carbon-summary` (`data-coverage`, `data-stored-coverage`), `details-page` (`data-artifact`, `data-revision-id`), and `price-editor` and `carbon-editor`, whose fields are named by their book paths (a row by its key: `rows[timber.POST.8x8].labor.from`, `materials[Straw].density_kg_m3`).
- **Tests:** Vitest replaces Leaflet with `tests/mapStub.tsx` (`vi.mock`), and the search takes an injected `fetch`. Playwright's UI server points the map at `https://tiles.e2e.invalid` and `https://search.e2e.invalid`, which `e2e/site-and-estimates.spec.ts` intercepts; it aborts and fails on any other external request.

## Alternatives, the comparison, and targets (UI-007)

- **Layout** (D177): an **Alternatives** panel in the side column after the Carbon summary and before the history, on the head only: the open alternatives oldest first (label, origin in words, "n changes", **Edit**, **Discard**), **Earlier alternatives** (closed `<details>`, newest first, with Recreate and Discard for an out-of-date one), **New alternative**, the **ready-made** buttons with one line each saying what they change (D180), **Compare**, **Your targets**, and **What's missing**. At three open alternatives every making button is disabled with "You have 3 open alternatives. Discard one to make another." (D169).
- **Editing an alternative** (D178): `#/projects/<id>/alternatives/<aid>` opens the whole workspace on its latest version. The editors read its candidate snapshot; `useAlternativeFlow` turns their commands into steps: routine ones are appended at once (`POST …/steps`), consequential ones previewed on the candidate (`…/steps/preview`) and appended from the impact dialog's **Add to alternative**. The step's error paths (`steps[n].args.…`) are mapped back to `args.…`. The views have Before / After (Before is the base revision's stored views), picking stays on in After, and the summaries, schedules, and members table read the candidate's artifacts at the version shown. Not on this route: the AI panel, the history, Your prices and carbon factors, and the revision bar. A closed or out-of-date alternative's editors are disabled (a `fieldset`), with its status line.
- **The comparison** (D177, D179): `#/projects/<id>/compare`, its own page, read each time it opens and after a change made on it (a target saved, a no-op or refused choice, **Compare again**), never in the workspace and never stored. The old table stays dimmed with "Updating…" while it re-reads; requests are not stacked; the header says when the figures were read. Rows in D139's order; "lowest" only as the server says; stored carbon on its own row; the over-capacity flag in text. **Show in views** returns to the workspace with the column's candidate under D117's banner and switch, with **Back to comparison**; it is held in the app's state (`AppContext.handoff`), never in the URL or storage.
- **Choosing** (§8): `useChoose` previews `ApplyAlternative {alternative_id, version}` through the editors' command flow; the dialog lists the changes with their classes and reads **Choose**. After the commit the workspace shows "Saved as revision n: chose '<label>'." with **Undo**. The history marks the revision "Chosen alternative: '<label>'".
- **Keeping a proposal:** an open proposal's card has **Keep as alternative** between Approve and Reject (no label, so the server uses the request text); the card then reads "Kept as alternative '<label>'." with **Open it**.
- **Your targets** (D141): three optional fields, each with **Not set**: dollars stored as `amount_minor`, tonnes to three decimals stored as whole kilograms, and a U-value in the units switch's system (imperial × `R_IP_PER_SI`). Saving creates no revision.
- **What's missing** (D181): `#/projects/<id>[/revisions/<rev>]/details/readiness`, linked from the summaries when they are partial or have missing information, and from the panel's footer, in a new tab with `rel="opener"` (D182).
- **Request keys** (D109): create, append, remove-last, and recreate send a fresh `crypto.randomUUID()`, retried with the same key on a network failure (`withKeyRetry`, 3 attempts).
- **Test hooks:** `alternatives-panel` (entries `data-alternative-id`, `data-status`, `data-origin`; `ready-made` with `data-kind`), `alternative-banner` (`data-alternative-id`, `data-version`, `data-step-count`), `comparison-page` (`data-revision`, `data-read-at`), `comparison` (`data-columns`, `data-state`; cells `data-row`, `data-column`), `lowest-cost` and `lowest-carbon` (`data-result`, `data-column`), `over-capacity-flag`, `targets-editor` (inputs named `budget.amount_minor`, `carbon_kg`, `wall_u_value_w_m2_k`), `details-page` (`data-alternative-id`, `data-version`), and `readiness-page`.
- **Tests:** `tests/ui007.test.tsx` (§19 tests 1–14 and 16) on the `ui007` captures of the fixture, which `tests/fakeApi.ts` routes; `e2e/alternatives.spec.ts` (§19 test 15).
