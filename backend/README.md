# Backend

Python backend for the Home Design Platform. It contains:
- the `model` module ([MODEL-001](../docs/implementation/tasks/MODEL-001.md), with typed commands from [MODEL-003](../docs/implementation/tasks/MODEL-003.md), model schema version 2 from [MODEL-005](../docs/implementation/tasks/MODEL-005.md), and version 3 from [MODEL-006](../docs/implementation/tasks/MODEL-006.md));
- the `timber` module ([TIMBER-001](../docs/implementation/tasks/TIMBER-001.md), [TIMBER-002](../docs/implementation/tasks/TIMBER-002.md));
- the `assemblies` module: the wall rule `vs02b-walls-1` and the template's assembly definitions ([ASM-001](../docs/implementation/tasks/ASM-001.md));
- the `project` module ([MODEL-004](../docs/implementation/tasks/MODEL-004.md));
- the artifact, geometry, and estimating modules ([ART-001](../docs/implementation/tasks/ART-001.md), [GEOM-001](../docs/implementation/tasks/GEOM-001.md), [EST-001](../docs/implementation/tasks/EST-001.md)); the estimate's cost by category and its price tables ([EST-002](../docs/implementation/tasks/EST-002.md)), with `HOMEDESIGN_ESTIMATING_TABLES` `real` by default and `test` in `scripts/dev.sh`, CI, and the tests;
- the `site` module: the private site's one site-load lookup, with the ASCE Hazard Tool and USGS adapters and offline stand-ins ([SITE-001](../docs/implementation/tasks/SITE-001.md), [analysis.md](../docs/architecture/analysis.md) §2); off unless `HOMEDESIGN_SITE_SNOW` and `HOMEDESIGN_SITE_ELEVATION` are set (`scripts/dev.sh` uses the stand-ins); its tests replay fixtures and never use the network;
- the `analysis` module: ASCE 7-22 gravity loads and NDS 2024 member checks, the `structural_checks` artifact, and its design-value and dead-load tables ([ANL-001](../docs/implementation/tasks/ANL-001.md), [analysis.md](../docs/architecture/analysis.md) §3–§8); `HOMEDESIGN_ANALYSIS_TABLES` is `real` by default and `test` in `scripts/dev.sh`, CI, and the tests;
- the HTTP API ([API-001](../docs/implementation/tasks/API-001.md)).

Together they provide the authoritative Pydantic schema for model schema version 3 snapshots (D028, D055), five-stage validation (D035, D046), the `vs02-frame-1` and `vs02b-walls-1` generators, RFC 8785 canonical serialization (D029, D030), typed commands, PostgreSQL revision persistence with concurrency, idempotency, and preview tokens, the four derived artifacts, and the `/api/v1` HTTP API. The browser client is in [`frontend/`](../frontend/README.md) ([UI-001](../docs/implementation/tasks/UI-001.md)).

## Setup

Requires [uv](https://docs.astral.sh/uv/). uv installs the pinned Python (`.python-version`, 3.12) and the locked dependencies (`uv.lock`).

```bash
cd backend
uv sync
```

## Database

Persistence uses PostgreSQL (psycopg 3, plain SQL migrations in `src/homedesign/project/migrations/`).

```bash
uv run python -m homedesign.project.migrate postgresql:///homedesign   # apply pending migrations
```

**Tests and your local server.** The test suite uses your local PostgreSQL server.
- **Connection:** `HOMEDESIGN_TEST_DATABASE_URL`, default `postgresql:///homedesign_test`.
- **Name guard:** the suite only accepts a database whose name starts with `homedesign_test`.
- **Clean start:** each session drops and recreates that one database and migrates it. Your user needs `CREATEDB`, which Homebrew's default user has.
- **No silent skips:** if the server is unreachable, the PostgreSQL tests fail rather than skip. The in-memory store runs the same contract tests without a database.

## Running the API

To run the API and the web app together, use `scripts/dev.sh` from the repository root (see the root README). To run the API alone:

```bash
uv run python -m homedesign.project.migrate postgresql:///homedesign   # once, and after each new migration
HOMEDESIGN_PREVIEW_KEY=$(openssl rand -hex 32) \
HOMEDESIGN_DATABASE_URL=postgresql:///homedesign \
HOMEDESIGN_DEV_TOKENS="dev-token=00000000-0000-4000-8000-000000000001" \
uv run uvicorn homedesign.api.app:create_app --factory
```

Call it with `Authorization: Bearer dev-token`. Interactive docs are at `/docs`, and the OpenAPI document at `/openapi.json`. Migrations are never run on startup.

| Setting | Meaning |
|---|---|
| `HOMEDESIGN_PREVIEW_KEY` | Preview-token HMAC key, hex, at least 32 bytes. **Required**: the server refuses to start without it (D047). Use a stable key, or outstanding preview tokens stop verifying on restart |
| `HOMEDESIGN_STORE` | `postgres` (default) or `memory` (development and tests only; data is lost on exit) |
| `HOMEDESIGN_DATABASE_URL` | PostgreSQL connection string; required for `postgres` |
| `HOMEDESIGN_DEV_TOKENS` | `token=actor-uuid,…` for the development authenticator (D050). Not for production |
| `HOMEDESIGN_CORS_ORIGINS` | Comma-separated browser origins for the UI; empty by default |

## Common commands

```bash
uv run pytest                                      # full test suite
uv run python -m homedesign.model.schema_export    # regenerate the JSON Schemas and openapi.v1.json in docs/architecture/schemas/
uv run python -m homedesign.model.schema_export --check   # fail if the committed schema is stale
uv run python -m homedesign.timber.fixture        # regenerate the Reference House 001 v2 fixture and packaged template (--check to verify)
uv run python -m homedesign.api.ui_fixtures        # regenerate the frontend's captured Reference House 001 fixtures
uv run python tests/integration/golden.py          # regenerate the golden scenario record (review the diff; TEST-001 §6)
HYPOTHESIS_PROFILE=thorough uv run pytest tests/integration/test_sequences.py   # 500 random command sequences instead of 40
uv run pytest tests/integration/test_sequences.py --hypothesis-show-statistics   # what the 40 `ci` sequences reach (TEST-002 §7, TEST-003 §7)
uv run pytest tests/test_budgets.py                # payload size and time budgets; prints each measurement (D063, D090, D121, D122, D125)
uv run pytest tests/integration/test_proposal_sequences.py --hypothesis-show-statistics   # what the 40 `ci` proposals reach (TEST-004 §7)
uv run python tests/evaluation/run.py --engine scripted --repeat 1 --out /tmp/try.json   # try the evaluation runner without a key
HOMEDESIGN_AI_ENGINE=anthropic HOMEDESIGN_AI_API_KEY=... uv run python tests/evaluation/run.py --repeat 3   # the evaluation run (D103, D124; never in CI)
```

**How the full run is split (TEST-006).** CI runs the backend tests in five jobs at once, and `../scripts/check.sh` runs the same groups. Each group can be run by hand from here:

| Group (CI job) | Command | Database |
|---|---|---|
| `backend-sequences` | `uv run pytest tests/integration/test_sequences.py` | none (memory store) |
| `backend-proposals` | `uv run pytest tests/integration/test_proposal_sequences.py tests/integration/test_reference_house.py` | `homedesign_test_proposals` |
| `backend-services` | `uv run pytest tests/test_proposals.py tests/test_impact.py tests/test_proposal_api.py` | `homedesign_test_services` |
| `backend-tests` | `uv run pytest` with `--ignore=` each file above and `tests/test_budgets.py` | `homedesign_test_rest` |
| `backend-budgets` | `uv run pytest tests/test_budgets.py` | none (memory store) |

`check.sh` starts the first four as background processes, each with its log in `.check/<group>.log` (ignored by git) and, if it uses PostgreSQL, its own database (the column above, on the server of `HOMEDESIGN_TEST_DATABASE_URL`; `homedesign_test` itself is left alone). When all four finish, it runs the budgets alone, so their times are not taken on a busy machine. If a group fails, `check.sh` prints its log and names it. The jobs, the gate `backend` that the ruleset requires, and `check.sh`'s groups must agree; `tests/test_ci_workflow.py` checks that. A new test file needs nothing: it runs in `backend-tests`. A file that makes `backend-tests` the slowest job moves to another group, in CI and in `check.sh` together.

`tests/api_support.py` checks every response against the OpenAPI document, but validates a given schema and exact response bytes only once per process (TEST-006 §5.4): repeats can only give the same answer. A response that fails is never recorded, so it fails every time, and the request-ID checks run on every call.

The golden scenario (`tests/integration/scenario.py`) runs every command over HTTP, `SetFrameParameters`, `SetConnectionType`, and the four wall commands included, with a rejection of each (TEST-001 §5, TEST-002 §6, TEST-003 §6). `check_transition` also checks, at every accepted step, that walls and wall framing keep their IDs and that no opening moves, appears, or disappears silently (TEST-003 §7.3). Under the default `ci` profile, `test_sequences.py` also gates what its 40 sequences reach: every command accepted, every command with out-of-bounds draws rejected, the narrow impacts of TEST-002 §7 and TEST-003 §7.4, and fit rejections of both opening commands and of a frame command. The sequences draw without Hypothesis's local constants (literals it finds in loaded modules), so the file draws the same alone as inside the full suite (TEST-003 §17); `--hypothesis-seed` has no effect under the derandomized `ci` profile. A change to the draw, or to the test function's source (it seeds the derandomized run), can change what they reach; the gate then names what is missing.

Since TEST-004 the golden scenario's app runs the scripted engine, and steps 7n–7v create, preview, reject, apply, and undo proposals; its replay reads `ApplyProposal`'s steps from a source holding the stored records (TEST-004 §6). `test_proposal_sequences.py` creates random proposals of 1 to 20 steps through the API with a fake engine (drawn from `test_sequences.draw_command`), checks the record against `run_steps`, the twin (the steps one at a time) against the committed snapshot, the commit against its preview, exact impact, and `check_transition(..., steps=)`; its own `ci` gate requires each outcome of TEST-004 §7.2. The evaluation set (`tests/evaluation/cases.py`, D124) and its runner (`run.py`) are test tooling; `test_evaluation.py` tests them with a fake engine, and the run itself needs the product owner's opt-in key (D103) and is recorded under `../tests/evaluation/runs/`.

## Using the library

```python
from homedesign.model import validate_bytes, snapshot_fingerprint

result = validate_bytes(open("snapshot.json", "rb").read())
if result.valid:
    print(snapshot_fingerprint(result.snapshot))   # sha256:… over the canonical snapshot
else:
    print(result.code, [issue.to_dict() for issue in result.issues])
```

- `validate_bytes(data)` parses untrusted JSON strictly (duplicate keys, NaN, size and depth limits) and validates it. `validate_value(obj)` validates an already-parsed value. Neither raises.
- `canonical_json(value)` and `fingerprint(value)` implement RFC 8785 for any I-JSON value. `canonical_snapshot(snapshot)` sorts `entities` by `id` first (D030).

## Layout

| Path | Contents |
|---|---|
| `src/homedesign/model/schema.py` | Pydantic models (stage 1 contract; JSON Schema is exported from here) |
| `src/homedesign/model/validation.py` | Stages 1–5, issue paths, `related_paths` |
| `src/homedesign/model/codes.py` | Detail-code catalog (must match building-model.md §6.1) |
| `src/homedesign/model/limits.py` | Schema versions, bounds, and tolerances (D031–D034, MODEL-005 §5) |
| `src/homedesign/model/connections.py` | The D054 connection catalog: junction classes, types, allowed pairs |
| `src/homedesign/model/jcs.py`, `canonical.py` | RFC 8785 and snapshot fingerprints |
| `src/homedesign/model/strict_json.py`, `paths.py` | Strict parser and D036 path rendering |
| `src/homedesign/model/commands/` | Typed commands: envelopes, `propose`/`propose_create`, D041 minting, diff and classification, packaged template |
| `src/homedesign/estimating/` | The price tables (`data/`, real and test) and their setting, the price book (the owner's overrides) and its validation, the `preliminary_estimate` builder (cost by category), exact half-even money rounding (EST-001, EST-002) |
| `src/homedesign/geometry/` | `plan2d` and `mesh3d` builders and payload models (GEOM-001) |
| `src/homedesign/dependencies/` | Artifact registry, envelope and manifest, `ArtifactService` (derive after commit, lazy recompute, status) |
| `src/homedesign/api/` | FastAPI app factory, routes, strict bodies, error envelope, request IDs, settings, development authentication (API-001) |
| `src/homedesign/project/` | `ProjectService` (create, preview, commit, reads), in-memory and PostgreSQL stores, preview tokens, migrations |
| `src/homedesign/timber/` | Rule registry, `vs02-frame-1` (`generate`), shared member and connection conformance, the fixture builder (`fixture.py`), and the `timber_schedule` builder (EST-001) |
| `tests/integration/` | Reference-house scenario, whole-house invariants, golden record, and property-based sequences of commands and of proposals with their outcome gates (TEST-001 to TEST-004) |
| `tests/evaluation/` | The VS-03 evaluation set and its runner (TEST-004 §10, D124); not collected by pytest |
| `tests/test_traceability.py` | The VS-01, VS-02, VS-02b, and VS-03 traceability matrices are complete and match their sources (TEST-001 §4, TEST-002 §5, TEST-003 §5, TEST-004 §5) |
| `tests/test_budgets.py` | Payload size and time budgets, including the stud infill house, the named largest wall case, and proposals (D063, D090, D121, D122, D125) |
| `tests/` | Fixture, mutation table, generator, JCS and inventory vectors, property tests, catalog-doc sync |
