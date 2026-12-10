# TEST-006 — Faster checks, none weaker

**Status:** Done (2026-12-09; §16 records the implementation notes and times). Agreed the same day. The product owner approved every recommendation in one reply: routine items 1–5 together, and judgment items 6–8 as recommended ([D156](../../product/decisions/D156-no-pytest-xdist-yet.md) no pytest-xdist yet, [D157](../../product/decisions/D157-property-sequences-unchanged.md) the property sequences unchanged, [D158](../../product/decisions/D158-budgets-stay-on-pull-requests.md) the budgets stay on every pull request). Drafted the same day.  
**Owner module:** tests and tooling only: `.github/workflows/ci.yml`, `scripts/check.sh`, `backend/tests/api_support.py` (item 4), a test of the split (§6.4), and, only if item 6 is approved, `backend/tests/conftest.py`, `backend/pyproject.toml`, and `backend/uv.lock`. No product code.  
**Slice:** none. Tooling across slices; D127 left "making the full checks faster" to "a task of its own".  
**Depends on:** [`ANL-001`](ANL-001.md) merged (PR #43). The measurements in §4 are on its head, `bf3de5d`, so they include `structural_checks`, which the property sequences now derive and check at every step. They are taken again on `main` before the implementation's pull request is opened (§10).  
**Unblocks:** a shorter wait for every code pull request, and for `scripts/check.sh` before each commit; nothing in VS-04 waits on it.

## 1. Objective

A code pull request waits about 53 minutes for CI (about an hour with ANL-001: 56 minutes of backend, then `e2e`), and `scripts/check.sh` takes about an hour locally, 42 minutes of it the backend tests. Almost all of it is one job, `backend`, running one `pytest` process on one core, and the `e2e` job waits for it before it starts. After this task:

- CI's wall time is set by the slowest group of tests, not their sum, and `e2e` no longer waits for the backend;
- `scripts/check.sh` runs the same groups side by side locally;
- the tests stop validating the same response bytes against the same schema more than once, which is nearly half of the command sequences' time;
- every test that runs today still runs on every code pull request, with the same examples, the same stores, the same gates, and the same ceilings, unless the product owner decides otherwise in items 7 or 8;
- the time budgets are still measured on a runner that is doing nothing else.

## 2. Inputs and governing documents

- [AGENTS.md](../../../AGENTS.md), "Collaboration workflow": CI before `main` moves, the ruleset on `main` requiring the checks by name, no auto-merge, new dependencies explained and approved.
- [TEST-001](TEST-001.md) §8: `scripts/check.sh` mirrors CI; no automatic retries; a flaky test is a bug.
- [D127](../../product/decisions/D127-docs-only-pull-requests.md): docs-only pull requests run only the docs checks; every job always runs, with no job-level `if`, because "a job skipped because a dependency failed would satisfy a required check"; each job's first step is `scripts/ci-scope.sh`.
- The budgets: [D063](../../product/decisions/D063-vs02-traceability-and-budgets.md) (medians of 5, gated in CI, no retries; "If any CI measurement exceeds half its ceiling, the implementation stops and reports"), [D090](../../product/decisions/D090-vs02b-budgets-and-named-wall-case.md), [D121](../../product/decisions/D121-vs03-proposal-server-time-ceilings.md), [D123](../../product/decisions/D123-vs03-proposal-browser-timings.md), [D125](../../product/decisions/D125-vs03-proposals-on-large-houses.md) (large houses printed, not gated).
- The property sequences: [TEST-002](TEST-002.md) §7, [TEST-003](TEST-003.md) §7 and §17, [TEST-004](TEST-004.md) §7 (40 derandomized `ci` examples, outcome gates) and §17.4.2 (the cost in CI, "about four times" the estimate, left as agreed and reported).
- Code: `.github/workflows/ci.yml`, `scripts/check.sh`, `scripts/ci-scope.sh`, `scripts/check-docs.sh`, `backend/tests/conftest.py` (the `ci` and `thorough` Hypothesis profiles, `pg_url`, `store`), `backend/tests/integration/` (`test_sequences.py`, `test_proposal_sequences.py`, `test_reference_house.py`, `invariants.py`), `backend/tests/test_budgets.py`, `backend/tests/test_ci_scope.py`, `frontend/playwright.config.ts`.

## 3. Scope

**In scope**

- Where the time goes, measured (§4).
- The CI workflow's jobs and their order (§5, §6).
- Running the backend tests in parallel, in CI and in `scripts/check.sh` (§5, §7).
- The tests' own cost of checking responses against the OpenAPI document (§5.4).
- The cost of the property sequences and the budgets, and what could change about where they run (§8, §9), for the product owner to decide.

**Non-goals**

- Making product code faster. Some findings point at it (§4.4: canonical JSON and repeated fingerprints); they are reported as a follow-up, not done here.
- Changing any test's assertions, examples, stores, gates, or ceilings, except as items 7 and 8 decide.
- Playwright's parallelism: it runs one worker (`workers: 1`), its 37 tests take about 5½ minutes in CI, and D063 and D123 gate browser timings that more workers on the same runner would disturb. Once `e2e` runs beside the backend (item 2) it is not on the critical path.
- The frontend and vectors jobs (about one minute and seven seconds).
- Retries of any kind (TEST-001 §8).

## 4. Where the time goes (measured while drafting)

**How measured.**
- **CI:** per-file times read from the backend job's log. GitHub stamps each line when it ends, and pytest ends a file's line when the next file starts, so a file's time is the gap between its line's stamp and the previous file's. The scripts are in the hand-over folder (§14).
- **Locally:** `uv run pytest --durations=40 --junitxml=…` in `backend/`, on PR #43's head `bf3de5d`, on the development machine (Apple A18 Pro: 2 performance and 4 efficiency cores, 8 GB), with its own database (`homedesign_test_test006`). Another session's `pytest` was running on the same machine for at least part of the run, so local figures may be a little high.
- **PR #43's head fails 12 tests locally** (§4.5). They fail at their final comparison or before a timed section, so the times below are the times of the work, except where marked.

### 4.1 CI: before and with ANL-001

- **Run 48395652915** (SITE-001, PR #41, the last code pull request before ANL-001) took 53 minutes: `backend` 46 min 22 s (its `pytest` step 45 min 59 s, 1,608 tests), then `e2e` 6 min 13 s (Playwright 5 min 34 s), which waits for `backend`. `frontend` and `vectors` took 70 s and 7 s, at the same time as `backend`.
- **Run 48444204118** (ANL-001, PR #43, `bf3de5d`): `backend` 56 min 35 s (`pytest` 56 min 9 s, 1,664 tests, the same 11 failures and 1 error as locally, §4.5); `e2e` was skipped because `backend` failed.

| Group | Files | Run 48395652915 | Run 48444204118 (ANL-001) |
|---|---|---|---|
| Command sequences | `integration/test_sequences.py` (3 tests; 1 property) | **12.1 min** | **15.0 min** |
| Proposal sequences | `integration/test_proposal_sequences.py` (3 tests; 1 property) | **6.9 min** | **8.3 min** |
| Golden scenario | `integration/test_reference_house.py` (memory, Postgres) | **4.3 min** | **5.2 min** |
| Budgets | `test_budgets.py` (22 tests) | **8.7 min** | **9.1 min** |
| `test_proposals.py`, `test_impact.py`, `test_proposal_api.py` | 3 files, about 280 tests | 3.1 + 2.2 + 1.7 = **7.0 min** | 3.9 + 3.3 + 2.2 = **9.4 min** |
| Everything else | 24 files (25 with ANL-001's `test_analysis.py`), about 1,300 tests | **6.9 min** (largest: `test_api.py` 1.0, `test_project.py` 1.0) | **9.0 min** |
| Drift checks | `schema_export`, `fixture`, `ui_fixtures --check` | 0.3 min | 0.3 min |

- **ANL-001 adds about 10 minutes** to the job (46 → 56), mostly in the property sequences: every step of every sequence now derives and checks `structural_checks` (command sequences +2.9 min, proposal sequences +1.4, golden scenario +0.9), and the impact and proposal tests derive one more artifact (+2.4 over the three files). Every file that derives artifacts got slower, most by about 1.2–1.3× (`test_api.py` 1.0 → 1.3 min); some of that may be the runner, since CI runners differ by up to about 1.5× between runs (TEST-004 §17.4.2).
- **CI against local:** 56.1 min against 41.4 min on the same code, 1.35×.

### 4.2 Locally, on PR #43's head (`bf3de5d`)

1,664 tests in **41 min 34 s** of wall time (user CPU 38 min 25 s: one core, the whole time).

| Group | Local | Largest single test |
|---|---|---|
| Command sequences | **10.4 min** | `test_random_command_sequences_keep_every_invariant`: 621.7 s (40 examples of 4–8 commands) |
| Proposal sequences | **6.3 min** | `test_random_proposals_keep_every_invariant`: 376.8 s (40 proposals of 1–20 steps) |
| Golden scenario | **3.7 min** | 109.9 s on each store |
| Budgets | **7.8 min** (a little low: six of its tests failed before their timed part, §4.5) | see §4.3 |
| Everything else | **13.3 min** | `test_site.py::test_coordinates_values_and_token_appear_nowhere_else[postgres]` 21.8 s; `test_evaluation.py::test_runner_scores_replies_against_expected_outcomes` 20.8 s; `test_proposals.py::test_always_consequential` 16 s × 4; `test_api.py::test_ui_fixtures_are_current` 16.3 s |

- **The two property tests are 25% and 15% of the whole run, in one test each.** Hypothesis runs a test's examples one after another in one process, so no amount of parallel hardware runs one property test faster than it runs today. Splitting it changes which examples run (§8).
- **The stores:** tests parametrized on PostgreSQL take 6.1 min in all and their memory twins 4.9 min; 30.4 min is in tests that are not parametrized by store (the sequences and the budgets use the memory store only). Dropping a store would save little and weaken a lot; it is not proposed.

### 4.3 The budgets, test by test (local)

| Kind | Tests | Local |
|---|---|---|
| **Gated times** (D063, D090, D121): previews, commits, the 20-step proposal's create / preview / views / commit | 9 | about 2.0 min (five of them failed before timing, §4.5; their full cost is a few seconds each) |
| **Gated sizes** (deterministic bytes, no timing): payloads, proposal bodies (`test_proposal_body_sizes_are_within_budget`, 112.9 s), the list page | 8 | 2.1 min |
| **Reported, not gated** (D125's large houses 131.4 s, D121's worst create 53.9 s, D090's named wall case's commit and preview 40.9 s) | 5 | 3.8 min |

Half the budgets' time measures things nobody gates. A quarter measures sizes, which do not need a quiet machine.

### 4.4 Where a sequence's time goes

Six examples of the command sequences (a probe profile, `max_examples=6`, derandomized; 39.7 s without the profiler), under `cProfile` and then timed with a counting wrapper around `jsonschema`'s `validate`:

- **About 47% is the tests' own check of every response against the OpenAPI document.** `Api.call` (`tests/api_support.py`) builds a `Draft202012Validator` for the response's schema and validates the body, on every call: 403 calls, 18.6 s of 39.7 s. The bodies are large (snapshots, `mesh3d`, `plan2d`), and the validator is pure Python.
- **58% of those validations repeat one already done:** 232 of the 403 are the same schema and the same body as an earlier call in the same run (a revision's snapshot, manifest, and artifacts are read again by `read_revision`, by `project_state` before and after each step, and by the next step). Skipping only those repeats took the six examples from **39.7 s to 26.4 s (−34%)**, with every distinct body still validated. §4.4.1 has the same measurement on the other slow files.
- **About 44% is the server's own work** through `TestClient`. Its largest part is canonical JSON (`model/jcs.py`, pure Python, recursive): 74,372 calls in the six examples, about a third of the profiled time, for fingerprints that are recomputed for the same snapshots (`snapshot_fingerprint` 364 times for at most about 40 revisions). That is product code and a product performance question (§3, non-goals); it is reported as a follow-up, not changed here.
- `check_fresh_build`, the invariants, and the impact property are small beside these (each under 4% of the profiled time).

#### 4.4.1 The same measurement on the other slow files (local, `bf3de5d`)

The probe skips a validation only when the same schema and the same body already passed earlier in the run. Six examples for the properties (`max_examples=6`):

| Test | Validations | Repeats | Validation time | Wall time, as today → repeats skipped |
|---|---|---|---|---|
| Command sequences (6 examples) | 403 | 232 (58%) | 18.6 s (47%) | 39.7 s → **26.4 s (−34%)** |
| Proposal sequences (6 examples) | 147 | 100 (68%) | 6.1 s (24%) | 25.6 s → **21.8 s (−15%)** |
| Golden scenario, memory store | 440 | 155 (35%) | 29.9 s (35%) | 84.3 s → **64.1 s (−24%)** |
| `test_impact.py`, `test_proposals.py`, `test_proposal_api.py` | 878 | 105 (12%) | 1.8 s (under 1%) | 289 s → 285 s (no change) |

So the record helps exactly the three integration files, which are the slowest jobs after item 1, and does nothing measurable elsewhere. (The golden scenario fails its comparison on `bf3de5d`, §4.5, at the end, after all of its work.)

### 4.5 PR #43's head fails 12 tests locally

On `bf3de5d`: the golden record (both stores; `structural_checks`' fingerprints differ), the command sequences' outcome gate (six impact sizes no longer reached, now that every command can impact one more artifact), six budgets that assert the old number of impacted artifacts before timing, `test_impact_is_exact_over_the_proposal`, and the VS-02b matrix (three new `DEP2b-7`–`DEP2b-9` items in its source). They are ANL-001's to settle before it merges, not this task's; they are listed because they shorten a few of the times above.

## 5. CI jobs, `check.sh`, and the tests' response checks (items 1–5)

### 5.1 The backend tests in five jobs (item 1, Routine)

One `pytest` process runs every backend test in turn, so the job takes the sum of its parts. GitHub gives a public repository's jobs a runner each (4 vCPUs on `ubuntu-latest`) and runs them at the same time, so five jobs take about as long as the slowest one. The groups follow §4.1's measurements; with ANL-001, four groups (the sequences, the budgets, and "everything else") would leave "everything else" the slowest at 18.7 min, so it is split in two by files:

| Job | Runs | Store | Postgres service | CI, run 48395652915 | CI, PR #43 |
|---|---|---|---|---|---|
| `backend-sequences` | `tests/integration/test_sequences.py` | memory | no | 12.1 min | **15.0 min** |
| `backend-proposals` | `tests/integration/test_proposal_sequences.py`, `tests/integration/test_reference_house.py` | memory; both for the golden scenario | yes | 11.1 min | 13.5 min |
| `backend-budgets` | `tests/test_budgets.py` | memory | no | 8.7 min | 9.1 min |
| `backend-services` | `tests/test_proposals.py`, `tests/test_impact.py`, `tests/test_proposal_api.py` | both | yes | 7.0 min | 9.4 min |
| `backend-tests` | everything else, then the three drift checks (`schema_export`, `fixture`, `ui_fixtures`) | both | yes | 7.2 min | 9.3 min |
| `backend` | the gate (§6.1) | — | — | seconds | seconds |

- **Each job sets itself up** (checkout, `ci-scope.sh`, uv with its cache, `uv sync --locked`): about 20 seconds, 30 with the Postgres container. Five jobs cost about two minutes more runner time than one; on a public repository, runner time is free.
- **The budgets get a runner to themselves.** Today nothing else runs while they run either (one process), but they run after about 20 minutes of other tests in the same process, beside the Postgres container. In their own job they run first on a fresh runner with no container; run alone locally, they took about half as long (§5.3, §9).
- **Hypothesis draws are unchanged where it matters.** The two gated property tests draw without "local constants" (`no_local_constants`, TEST-003 §17), so what they reach does not depend on which modules the job loaded. The other derandomized Hypothesis tests can draw different, still fixed, examples in a job that loads fewer modules than the full run. That is already true of a file run alone; it is noted, not changed.
- **Expected CI time:** the slowest job plus setup: about **15½ minutes** on ANL-001's figures (12½ on SITE-001's), against 56 (and 53) today, with `e2e` (item 2) inside that time. The command sequences set the pace; with item 4 (§5.4) they and `backend-proposals` drop to about 10–11 minutes, and CI to about **12** (estimated).
- **The groups are a starting point.** The implementation re-balances them by files from the first CI run's times, within this shape (named groups, one catch-all), and records the times.
- **`backend-services` names its files; `backend-tests` names none** (§6.3). When a file grows enough to make `backend-tests` the slowest, it moves to `backend-services` or a new job, in a change of its own.

### 5.2 `e2e` beside the backend (item 2, Routine)

`e2e` has `needs: [backend, frontend]`, so Playwright (about 6 minutes) starts only after the backend job: run 48395652915 took 53 minutes, 46 for `backend` and then 6 for `e2e`. `e2e` starts its own API server from the backend's code with the memory store; it uses nothing the backend job produces. Dropping `needs` runs it from the start.

- **Cost:** when the backend fails, `e2e` still runs its 6 minutes, and a pull request can show two failures where it showed one and a skip. On a public repository the minutes are free.
- **It also removes a trap** D127 points at: a job skipped because its dependency failed reports success. Today that is harmless, because `backend` itself is required and failed; without `needs`, no required job can be skipped.
- `frontend` takes about a minute, so `needs: [frontend]` alone would delay `e2e` by a minute for no check. Dropped as well.

### 5.3 `scripts/check.sh` runs the same groups (item 3, Routine)

`scripts/check.sh` mirrors CI (TEST-001 §8). Locally, the machine has several cores, and today the backend tests use one. Without any new dependency, `check.sh` can run the groups of §5.1 at the same time:

1. `backend-sequences`, `backend-proposals`, `backend-services`, and `backend-tests` as four background `pytest` processes, each writing its output to a log file under `backend/.check/` (ignored by git), and the three that use Postgres each with its own database (`HOMEDESIGN_TEST_DATABASE_URL=…/homedesign_test_proposals`, `…/homedesign_test_services`, `…/homedesign_test_rest`; the name guard accepts any name starting with `homedesign_test`);
2. after all four finish, `backend-budgets` **alone**, so its timings are not taken on a loaded machine (a ceiling failed only because other processes were running would be a false stop under D063's rule);
3. on a failure, the failed group's log is printed and `check.sh` stops, naming the group, as it names a step today.

**Measured locally** on `bf3de5d` (three processes, before `backend-services` was split off): the three groups took **15.3 min** side by side (command sequences 13.1, proposal sequences and golden scenario 12.2, everything else 15.2; each 1.1–1.3× its time alone, from sharing the cores), then the budgets alone **4.3 min**: **19.6 min against 41.6 min** for one process. With `backend-services` as a fourth process, the slowest group should be the command sequences, at about 13 min under load (estimated). The frontend steps stay after the backend, in today's order; running them during the backend tests would save about a minute and interleave failures.

The budgets took 4.3 min alone against 7.8 min inside the full run, on the same code (the same six of them failed the same way). The cause was not established: the full run shared the machine with another session's tests for longer, and had run for half an hour in one process before them. Either way, the budgets measured alone, as here and as `backend-budgets` would be, are the cleaner measurement.

*If item 6 is approved,* `check.sh` instead runs `pytest -n <N> --ignore=tests/test_budgets.py`, then the budgets alone (§7).

### 5.4 Validate each distinct response once (item 4, Routine; test-only)

`Api.call` (`tests/api_support.py`) checks every response against the OpenAPI document's schema for its status, and its request ID (API-001 §9; interfaces.md §9, contract test 1). §4.4 found that this is about 47% of a command sequence's time, and that 58% of the validations repeat an earlier one exactly.

- **Keep a process-wide record of what has passed:** the schema's reference and the SHA-256 of the response's exact bytes (`response.content`). A response whose (reference, hash) has already passed is not validated again; anything else is validated as today, and a failure is never recorded, so it fails every time.
- **Build each schema's validator once** (`functools.cache` on the reference), instead of on every call.
- **Why nothing is weaker:** validation is a pure function of the schema and the parsed body, and equal bytes parse to equal bodies, so a repeat could only give the same answer. Every distinct response is still validated; the request-ID checks and the error body's `request_id` check still run on every call. The OpenAPI document is fixed for the run.
- **Measured** (§4.4.1, a probe wrapper that skips exact repeats): the command sequences −34%, the proposal sequences −15%, the golden scenario −24%; no change elsewhere. In CI that would bring `backend-sequences` from 15.0 to about 10 min and `backend-proposals` from 13.5 to about 11 (estimated from the local ratios).
- *A faster validator* (a compiled JSON Schema library) would cut the remaining, distinct validations too, but it is a new dependency and the record already removes most of the cost; not proposed.

### 5.5 Documents (item 5, Routine)

- TEST-001 §8's job table gains the new jobs, with an amendment note dated as the change; the workflow's header comment says what the gate is for.
- `backend/README.md` says how `check.sh` runs the groups, and how to run one group by hand.
- The roadmap's status, and this file's implementation notes with the CI time before and after.

## 6. Keeping every check, and the required checks

### 6.1 The ruleset stays as it is (item 1)

The ruleset on `main` requires four checks by name: `backend`, `vectors`, `frontend`, and `e2e` (read from the repository's ruleset on 2026-12-09). New job names are not required by it, so a pull request whose `backend-sequences` failed could still be merged unless something else fails.

**`backend` becomes the gate.** It needs the new jobs, runs whatever their results (`if: always()`), and fails unless each one's result is `success`:

```yaml
  backend:
    needs: [backend-sequences, backend-proposals, backend-budgets, backend-services, backend-tests]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - env:
          NEEDS: ${{ toJSON(needs) }}
        run: echo "$NEEDS" | jq -e 'all(.[]; .result == "success")'
```

- **Why `if: always()` does not break D127's rule.** D127 forbids a job-level `if` because "a job skipped because a dependency failed would satisfy a required check". Without `if: always()`, that is exactly what `needs` would do: a failed group would skip `backend`, and a skipped required check counts as passed. With it, `backend` always runs and fails on a failed, cancelled, or skipped group. The groups themselves keep D127's per-step switch and no job-level `if`.
- **The ruleset needs no change**, so the implementation's own pull request is checked by the rules it is merged under, and no other pull request is blocked while it is open.
- *Alternative:* require the new names in the ruleset and drop the gate. The owner changes the ruleset at the moment of the merge: before it, every open pull request is blocked on checks that do not exist yet; after it, `backend` (the old job) is no longer reported, so the old name must be removed at the same time. Every later regrouping repeats this. Not recommended.

### 6.2 Docs-only pull requests (D127)

Each new job runs `scripts/ci-scope.sh` first and skips its steps when the pull request is docs-only, as every job does today, so it passes in seconds. `scripts/check-docs.sh` moves to `backend-tests` (it needs uv and the backend). The gate then sees five successes. A docs-only pull request still clears in a few minutes.

### 6.3 Nothing falls between the groups

`backend-tests` runs **everything except** the files the other groups name (`--ignore=` each one), so a new test file lands there by default and no test can be in no group. A file named by two groups would run twice, which costs time but drops nothing.

### 6.4 A test of the split (part of item 1; test-only)

A new `backend/tests/test_ci_workflow.py` reads `ci.yml` as text and checks that (no YAML parser is installed, and the checks need only job names, `needs`, `if`, and `--ignore=` arguments; adding PyYAML for this would be a new dependency, not proposed):

- every file a group names exists and is ignored by `backend-tests`, and no file is named by two groups;
- the gate `needs` every job whose name starts with `backend-` and has `if: always()`;
- every job but the gate runs `scripts/ci-scope.sh` as its first step after checkout, and no job but the gate has a job-level `if` (D127);
- `scripts/check.sh` names the same groups (§5.3).

So a group added to the workflow without the gate, or a file moved without its `--ignore`, fails the suite.

## 7. Parallel tests with pytest-xdist (item 6)

**What it is.** [pytest-xdist](https://pypi.org/project/pytest-xdist/), from the pytest project (MIT license; one dependency, `execnet`, also pytest's, MIT): `pytest -n N` runs the tests in N worker processes. It would be a dev dependency only (the dev group in `backend/pyproject.toml`, pinned in `uv.lock`); nothing ships with the product.

**What it takes to use it here.**
- **One database per worker:** `pg_url` (session-scoped, `conftest.py`) appends the worker's ID to the database name, `homedesign_test_gw0`, `homedesign_test_gw1`, … (`PYTEST_XDIST_WORKER`), which the name guard accepts. Without workers, the name is unchanged.
- **The budgets run alone** (`--ignore=tests/test_budgets.py`, then `pytest tests/test_budgets.py` without `-n`): timed with other workers on the same cores, the medians would rise, and a ceiling crossed only because of the load would be a false stop under D063's rule.
- **`--dist loadfile`**: a module's tests stay in one worker, so module-scoped fixtures (the largest frame, the outcome gates) are built once, and each gate sees all of its module's examples. `--dist load` balances better but builds module fixtures once per worker; measure both.
- **Hypothesis's "local constants."** Hypothesis also draws numbers it finds in the modules loaded so far (TEST-003 §17). The two gated properties switch this off (`no_local_constants`). The other derandomized Hypothesis tests do not, so under xdist, where which modules a worker has loaded depends on which tests it happened to get, **they could draw different examples from one run to the next.** That would break TEST-001 §8's "deterministic by default". The fix is test-only: apply `no_local_constants` (or the equivalent) to every Hypothesis test from `conftest.py`, so their draws depend only on their own module and the code. Their examples then change once, deterministically.
- **Hidden order dependencies:** a test that passes only after another one ran in the same process fails under xdist. That is a test bug, fixed in the same change.

**What it would buy: little, after items 1, 3, and 4.** No number of workers runs one property test faster (§4.2), and the command sequences are the longest test.

| Where | Items 1–4, no new dependency | With xdist as well |
|---|---|---|
| CI | the slowest of five jobs, the command sequences (§5.1) | the same: xdist would only speed up jobs that already finish first |
| Locally | 19.6 min measured with three groups side by side (§5.3); less with four groups and item 4 | estimated about 1–3 min less: the same command-sequence test bounds it, and this machine has 2 performance cores and 4 efficiency cores (not measured: xdist is not installed) |

**Recommendation: not now.** Items 1, 3, and 4 give the gain with no dependency and no change to how Hypothesis draws. xdist becomes worth it if the jobs other than the sequences grow past them, and a sixth job split by files would fix that too.

*Alternatives:* (a) **approve it**, for `backend-tests` and `backend-services` in CI and for `check.sh`, with the per-worker databases, the budgets alone, and the conftest-wide determinism fix; (b) **approve it for local use only**, leaving CI on item 1's jobs.

## 8. The property sequences (item 7)

**What they are.** `test_random_command_sequences_keep_every_invariant` (TEST-002, TEST-003) and `test_random_proposals_keep_every_invariant` (TEST-004) each run 40 derandomized examples under the `ci` profile, through the API, on the **memory store only** (they build `make_api(MemoryStore(), …)` themselves), and check the whole-house invariants, a fresh build of every artifact, and the impact property after every step. Each has an outcome gate: the 40 examples must reach every listed outcome, or the module fails. `HYPOTHESIS_PROFILE=thorough` runs 500, by hand.

**Running the random sequences on the memory store only, a natural first idea, is already the case.** The only test that runs a whole scenario on both stores is the golden scenario (3.7 min locally for both); the stores' contract tests run on both by design (MODEL-004 §7).

**Item 4 makes them cheaper without changing what they check** (§4.4, §5.4): about a third off the command sequences, which set CI's pace after item 1. Beyond that, every way to make them cheaper changes what a pull request checks:

| Option | `backend-sequences` in CI (15.0 min on ANL-001 today; about 10 min after item 4, estimated) | What changes |
|---|---|---|
| **(a) Keep them as they are** (recommended) | about 10 min | Nothing. After items 1–4, the whole run takes about as long as this job. |
| (b) Shard each property into 2 jobs of 20 examples, one gate over the union | about half | The same number of examples, but different ones: a derandomized run's examples depend on the ones before it, so two 20-example shards are not today's 40. The gates need the outcomes of two jobs, which means writing them to a file each job uploads and a step that joins them. Then the other jobs (about 9 min each today) set the pace, so CI drops by only a minute or two. |
| (c) 20 examples per pull request, 40 or 500 in a scheduled run | about half | Weaker per pull request: half the examples, and the gates, tuned so that the 40 `ci` examples reach every outcome (TEST-002 §7), must be re-tuned to what 20 reach. A scheduled run needs a `schedule:` trigger, which CI does not have (it runs on pull requests only), and its failures land after the merge. |
| (d) Shorter sequences (fewer steps per example) | in proportion | Weaker: fewer steps reach fewer states that depend on earlier ones; the command sequences take "at least 4 steps, so each sequence reaches past its first, shared choices" (TEST-003 §7.2). |

**Recommendation: (a).** After items 1–4 the command sequences and the other jobs take about the same time, so (b) and (c) would take a minute or two off CI, and (c) and (d) check less on every pull request. If the product owner later wants CI well under 10 minutes, (b) is the option that keeps the number of examples, and it needs the other jobs split further as well.

## 9. The budgets (item 8)

D063: time ceilings are "gated in CI, with no retries", medians of 5, and "If any CI measurement exceeds half its ceiling, the implementation stops and reports to the product owner rather than raising the ceiling." D090, D121, and D125 add to the same file.

**After item 1, the budgets are not what CI waits for.** Their job (9.1 min in CI on ANL-001's run, and the budgets took 4.3 min locally when run alone against 7.8 min inside the full run, §5.3) ends no later than the slowest job (§5.1), so moving them off the per-pull-request path saves **no wall time**. It would save runner minutes, which are free here.

Moving them would cost what D063 bought: a regression that doubles a preview's time is caught by the pull request that causes it, not by a scheduled run days later, after other changes landed on top of it.

**Their own job is also better for the measurements than today's run.** Today they run in the same process after about 20 minutes of other tests, with the Postgres container on the same runner. In their own job they run first, on a fresh runner, with no container beside them; locally, alone, they took about half as long (§5.3). The first CI run will show whether the times move; any gated time above half its ceiling is reported under D063's rule, as always.

What could move without touching a gate, if the product owner wants fewer minutes: the five reported-only tests (§4.3, 3.8 min of the full local run) to a scheduled or manual run. D125 says the large houses are "printed, not gated", and nothing reads the print on a pull request. It saves no wall time either.

## 10. Acceptance criteria and automated tests

1. **The same tests run.** On the implementation's pull request, the union of the five backend jobs' collected test IDs equals one `pytest --collect-only -q` of the whole suite, with no ID twice (checked once by hand from the jobs' logs and recorded in the implementation notes), and each job's pass count adds up to the total.
2. **The split is guarded:** `test_ci_workflow.py` (§6.4) passes, and fails if a group's file is not ignored by `backend-tests`, if a `backend-*` job is missing from the gate's `needs`, if the gate loses `if: always()`, or if a job has another job-level `if`.
3. **The gate fails when a group fails:** shown once on a throwaway branch (a deliberately failing test in one group makes `backend` fail, and a cancelled group does too), recorded in the implementation notes, not merged.
4. **Docs-only pull requests** still pass every required check in a few minutes, with `check-docs.sh` run once (this file's own pull request is the example of today's behavior; the implementation's notes record the first docs-only run after it).
5. **Nothing weaker:** no change to `max_examples`, `derandomize`, the gates' outcome lists, any ceiling, `RUNS`, the stores a test uses, or the Playwright config, except as items 7 and 8 decide.
6. **The response check (item 4):** a test shows that a response that fails its schema fails on every call, not only the first (a failure is never recorded as passed), that a response with different bytes under the same schema is validated, and that the request-ID checks run on every call. The suite passes with the record, and fails as before when a response is broken on purpose (tried once by hand, not committed).
7. **Times:** CI's wall time for a code pull request and `scripts/check.sh`'s backend time are measured and recorded before and after. Every gated budget time in the new `backend-budgets` job is compared with the last run before the change; any time above half its ceiling is reported under D063's rule.
8. `scripts/check.sh` passes locally and stops with the failed group's name and log when a group fails (tried once with a deliberately failing test, not committed).

## 11. Proposals for approval

**Routine** (they follow from TEST-001 §8, D127, and AGENTS.md's CI workflow, and change no check; they can be approved together; item 4 is test-only). **All five approved together (2026-12-09).**

1. **Five backend jobs and a gate** (§5.1, §6): `backend-sequences`, `backend-proposals`, `backend-budgets`, `backend-services`, and `backend-tests` (everything else and the drift checks), each with D127's scope step; `backend` becomes the gate that needs all five and fails unless each succeeded; the ruleset is unchanged; `test_ci_workflow.py` guards the split.
2. **`e2e` without `needs`** (§5.2): Playwright starts with the other jobs.
3. **`scripts/check.sh` runs the groups side by side** (§5.3): four background `pytest` processes with their own databases and logs, then the budgets alone.
4. **Validate each distinct response once** (§5.4): a record of (schema, SHA-256 of the response bytes) that passed, and each schema's validator built once.
5. **Documents** (§5.5): TEST-001 §8's table, the workflow's comment, `backend/README.md`, the roadmap, and this file's implementation notes.

**Together, items 1–4:** CI from about 56 minutes to about **12** (estimated: the slowest backend job, `backend-proposals` at about 11 min, plus setup, with `e2e` beside it), and `scripts/check.sh`'s backend tests from about 42 minutes to under 20 locally (measured 19.6 with items 1 and 3 only, §5.3).

**Your judgment** (one at a time, in this order). **All three approved as recommended (2026-12-09), in one reply: [D156](../../product/decisions/D156-no-pytest-xdist-yet.md)–[D158](../../product/decisions/D158-budgets-stay-on-pull-requests.md).**

6. ~~**pytest-xdist**~~ **Approved as recommended: [D156](../../product/decisions/D156-no-pytest-xdist-yet.md)** (2026-12-09). (§7; a new dev dependency.)
   *Recommendation:* **not now.** After items 1–4 it would not shorten CI, whose slowest job is one property test, and would save an estimated 1–3 minutes locally, for a new dependency, per-worker databases, and a conftest-wide fix so Hypothesis's draws do not depend on which worker ran what.
   *Alternatives:* (a) approve it for `backend-tests`, `backend-services`, and `check.sh`; (b) approve it for local use only.
7. ~~**Cheaper property sequences**~~ **Approved as recommended, (a): [D157](../../product/decisions/D157-property-sequences-unchanged.md)** (2026-12-09). (§8; changes what a pull request checks.)
   *Recommendation:* **(a) keep them as they are**: 40 examples each, on every pull request. After items 1–4 the command sequences take about as long as the other jobs, so cutting them would take a minute or two off CI.
   *Alternatives:* (b) two shards of 20 per property, with one gate over both jobs' outcomes (the same number of examples, different ones); (c) 20 examples per pull request and 40 or 500 in a new scheduled run (weaker per pull request; the gates re-tuned); (d) shorter sequences (weaker).
8. ~~**The budgets off the per-pull-request path**~~ **Approved as recommended: [D158](../../product/decisions/D158-budgets-stay-on-pull-requests.md)** (2026-12-09). (§9; conflicts with D063, "gated in CI".)
   *Recommendation:* **keep them on every pull request**, in their own job. After item 1 CI does not wait for them, so moving them saves no wall time, and a time regression would be found after its merge instead of on its pull request.
   *Alternatives:* (a) move only the five reported-only tests (D125's large houses, D121's worst create, D090's named wall case's commit and preview; 3.8 min of the full local run) to a scheduled or manual run, leaving every gate on pull requests; (b) move all of them to a scheduled run, which would change D063.

**Order of discussion:** 6, 7, 8. Item 6 changes what items 7 and 8 would gain; 7 and 8 are independent of each other.

## 12. Errors, security, and migration

- **No change to the ruleset** (§6.1). If the product owner prefers to require the new names instead (item 1's alternative), the ruleset change and the merge must happen together, and the owner makes it; the implementing session does not have, and must not ask for, admin rights.
- **No secrets, no new permissions:** the workflow keeps `permissions: contents: read`; the new jobs use the same pinned actions (same SHAs).
- **A failed or cancelled group fails the gate**, and the gate's log shows each group's result. `concurrency: cancel-in-progress` still cancels the whole run on a new push.
- **Local databases:** `check.sh` creates and drops `homedesign_test_*` databases only (the name guard); it leaves `homedesign_test`, which a developer's plain `uv run pytest` uses, alone. With item 6, each xdist worker drops and creates its own `homedesign_test_gw<N>`.
- **No migration:** no schema, no data, no product behavior.

## 13. Implementation guidance (not prescriptive)

- **Order:** item 4 first (test-only; it shortens every later measurement); then items 1–2 in the workflow, with §6.4's test; then `check.sh` (item 3); then items 6–8 as decided. Measure CI on the pull request before writing the implementation notes.
- **Item 4's record** lives in `tests/api_support.py` beside `Api.call`; key it by the schema's `$ref` string and `hashlib.sha256(response.content).digest()`, and add to it only after `validate` returns.
- **The gate's step** must fail on `skipped` and `cancelled` as well as `failure`: compare every result to `success`, do not look for `failure`.
- **One group by hand:** `uv run pytest tests/integration/test_sequences.py`, as `backend/README.md` already shows.
- **`check.sh`'s background processes:** start each with `&`, keep its PID, `wait` on each in turn and record its status; print the log of each failed group; remove nothing the developer did not create.
- **Do not** add retries, `continue-on-error`, `pytest-rerunfailures`, or a timeout that skips; do not change `max_examples`, `derandomize`, any ceiling, or `RUNS` except as items 7 and 8 decide.

## 14. Hand-over (drafting)

The drafting session's measurements and scripts are in the shared notes folder `local_ec000d3a-35d2-4ccb-aa34-bc304b8d9729`, under `test006/`:
- `TEST-006-draft-handover.md`: how each figure in §4 and §5.3 was taken;
- `ci_file_times.py`: per-file times from a GitHub Actions log (§4.1);
- `junit_files.py`, `junit-bf3de5d.xml`, `durations-bf3de5d.txt`: the local run (§4.2, §4.3);
- `probe_profile.py` (a `max_examples=6` Hypothesis profile) and `probe_memo.py` (counts repeated validations; with `PROBE_MEMO=1` it skips them), loaded with `PYTHONPATH=… pytest -p probe_profile -p probe_memo` (§4.4).

Next: implement `TEST-006` in its own session (all items decided, 2026-12-09: items 1–5 as written, no pytest-xdist, the sequences and budgets unchanged), after ANL-001 merges. Measure again on `main` first: ANL-001's fixes (§4.5) can move the figures.

## 15. Definition of done

- §10 passes; `scripts/check.sh` and CI pass on the implementation's pull request.
- The workflow's header comment, TEST-001 §8's job table, and `backend/README.md` (how to run the tests) describe what was built.
- The roadmap's status is updated; the measured CI time before and after is recorded in this file's implementation notes.
- Changed files, tests, limitations, and next steps are summarized (AGENTS.md).

## 16. Implementation notes (2026-12-09)

**Implemented on `main` at `2fbabbf`, before ANL-001 merged.** The dependency on ANL-001 was for the measurements in §4. ANL-001 (PR #43) was still open and failing (§4.5), so this was implemented on `main` as it stood. The "before" figures are §4's. The baseline was not measured again, by the product owner's choice: §4 had just been measured. ANL-001 rebases onto the new workflow; its `test_analysis.py` lands in `backend-tests` with no change.

**Delivered, as agreed (items 1–5; D156–D158: no pytest-xdist, the sequences and the budgets unchanged):**
- **Item 4:** `tests/api_support.py` builds each schema's validator once (`validator_for`, `functools.cache` on the `$ref`) and keeps `VALIDATED`, a process-wide set of (`$ref`, SHA-256 of `response.content`) pairs. A pair is added only after `validate` returns. `conforms` uses the same cached validators. `tests/test_api_support.py` (3 tests, a stub client that returns exact bytes) shows three things: a failing response fails on every call and is never recorded; other bytes under the same schema are validated; and the request-ID checks (the header's UUID, the error body's `request_id`) run on every call, including calls whose validation was skipped.
- **Items 1–2:** `.github/workflows/ci.yml` has the five jobs of §5.1, with the same pinned actions and `permissions: contents: read`. Each job starts with checkout and `scripts/ci-scope.sh` and has no job-level `if`. The four named groups skip uv on a docs-only pull request too. `backend-tests` runs `check-docs.sh` there. `backend` is the gate: `needs` all five, `if: always()`. It prints each result and then runs `jq -e 'all(.[]; .result == "success")'` on `toJSON(needs)`. `e2e` has no `needs`. The ruleset is unchanged.
- **§6.4:** `tests/test_ci_workflow.py` reads `ci.yml` and `check.sh` as text. It checks the committed files (no problems), and 13 ways of breaking them that must each be found:
  - a group's file not ignored by `backend-tests`;
  - a file in two groups, or a file that does not exist;
  - a `backend-*` job missing from the gate;
  - the gate without `if: always()`, or looking for `failure` instead of requiring `success`;
  - a group with a job-level `if`, or without the scope step;
  - `e2e` with `needs`;
  - `continue-on-error`;
  - `check.sh`'s groups or files differing from CI's.
- **Item 3:** `scripts/check.sh` runs `backend-sequences`, `backend-proposals` (`homedesign_test_proposals`), `backend-services` (`homedesign_test_services`), and `backend-tests` (`homedesign_test_rest`, ignoring every file the others name and the budgets) as background processes. Their logs go to `backend/.check/<group>.log`, which git ignores. It waits on each, prints the log of each failed group, and stops naming them; then it runs `tests/test_budgets.py` alone. The other databases' names come from `HOMEDESIGN_TEST_DATABASE_URL` (default `postgresql:///homedesign_test`) with the name replaced. An exit trap stops the background processes if `check.sh` is interrupted.
- **Item 5:** TEST-001 §8's job table (amended), the workflow's header comment, `backend/README.md` (the groups, how to run one by hand, the record), and the roadmap.

**§10, criterion by criterion:**
1. **The same tests run.** Locally, `pytest --collect-only -q` of the whole suite gives 1,626 IDs. The five groups' collections give 3 + 5 + 22 + 278 + 1,318 = 1,626 IDs, identical as sets, none twice. In the pull request's CI run [48460025661](https://github.com/pursuingpareto/home-design/actions/runs/48460025661), the jobs passed 3, 5, 22, 278, and 1,318 tests: 1,626.
2. **The split is guarded:** `test_ci_workflow.py` passes (15 tests).
3. **The gate fails when a group fails:** shown on throwaway branches, not merged. `throwaway/test006-gate-failure` added a failing test file, which landed in `backend-tests` by default. In run [48460059504](https://github.com/pursuingpareto/home-design/actions/runs/48460059504), `backend-tests` failed (1 failed, 1,318 passed), the other four groups passed, and `backend` failed. On `throwaway/test006-gate-cancel`, run [48460063386](https://github.com/pursuingpareto/home-design/actions/runs/48460063386) was cancelled while the groups ran: each group's result was `cancelled`, the gate still ran (`if: always()`), and it failed.
4. **Docs-only pull requests:** shown on a throwaway draft pull request (#46, a one-line Markdown change against this branch, closed unmerged). Run [48462662944](https://github.com/pursuingpareto/home-design/actions/runs/48462662944) gave `docs_only=true`. Every job passed in **1 min 13 s**, with `check-docs.sh` run once, in `backend-tests`. The four named groups skipped every step after the scope step, and the gate saw five successes.
5. **Nothing weaker:** no change to `max_examples`, `derandomize`, the outcome gates, any ceiling, `RUNS`, the stores a test uses, or the Playwright config. No retries, no `continue-on-error`, no new dependency.
6. **The response check:** `test_api_support.py` passes. By hand, not committed: `get_project` was made to return an extra property. `test_api.py` and `test_sequences.py` then failed with `ValidationError: Additional properties are not allowed ('broken_on_purpose' was unexpected)` on every call that read it, as before the record.
7. **Times:** below. Every gated budget time in `backend-budgets` is under half its ceiling. The highest is 42%: the commit with all five artifacts, largest supported frame, 2,103 ms of 5 s. Against SITE-001's run 48395652915, the last code run before the change, the 20 measurements are 3–20% slower (for example, the v3 width-edit preview 233 → 278 ms, the 20-step proposal commit 3,104 → 3,324 ms). That is within the variance between CI runners (TEST-004 §17.4.2). Running alone on a fresh runner did not make them faster in CI, as it did locally (§5.3); nothing crosses D063's line.
8. **`check.sh` on a failure:** `scripts/check.sh` passes locally (20 min 43 s). It was tried once with a deliberately failing test file, not committed, which landed in `backend-tests`. The other three groups passed and reported their counts. `check.sh` then printed `backend/.check/backend-tests.log`, with `FAILED tests/test_zz_throwaway_check.py::test_fails_on_purpose`. It stopped with `✗ check.sh failed during: backend: tests, failed group(s): backend-tests (logs in backend/.check/)` and exit status 1, before the budgets. No background `pytest` was left running.

**Times, before and after:**

| | Before | After |
|---|---|---|
| CI, code pull request, wall | 53 min (run 48395652915: `backend` 46 min 22 s, then `e2e` 6 min 13 s); 56 min of `backend` alone with ANL-001 (§4.1) | **14 min 35 s** in run 48460025661: the groups and `e2e` were done 9 min 29 s after the start, then the gate took 5 min to start (it most likely waited for a runner, with the two throwaway runs' 18 jobs running at the same time) |
| `backend-sequences` | 12.1 min (§4.1) | 5 min 44 s (`pytest` 5 min 34 s): item 4 took more than half off, more than §4.4's −34% |
| `backend-proposals` | 11.1 min | 6 min 36 s (`pytest` 6 min 11 s) |
| `backend-budgets` | 8.7 min | **9 min 26 s** (`pytest` 9 min 14 s): now the slowest job |
| `backend-services` | 7.0 min | 8 min 7 s (`pytest` 7 min 39 s) |
| `backend-tests` (and the drift checks) | 7.2 min | 8 min 47 s (`pytest` 8 min 2 s) |
| `e2e` | 6 min 13 s, after `backend` | 6 min 3 s, from the start |
| `scripts/check.sh`, backend tests, local | about 42 min in one process (41 min 34 s on `bf3de5d`, §4.2) | **14 min 57 s**: the four groups side by side 9 min 34 s (sequences 8:49, proposals 9:34, services 8:18, rest 8:42), then the budgets alone 5 min 23 s |
| `scripts/check.sh`, everything, local | about an hour | **20 min 43 s** |

- **CI's pace is now the budgets**, about 9½ minutes of setup and tests. CI should take about 10 minutes for a code pull request when the runners are free, under §5.1's estimate of 12. D158 keeps the budgets on every pull request. Their five reported-only tests (§9, alternative (a)) are what could move if the product owner wants more off.
- **The groups are balanced well enough** (5¾–9½ min). No re-balancing was needed (§5.1).

**Limitations and follow-ups:**
- The local groups share this machine's 6 cores (2 performance), so each took 1.6–2.5× its CI time. The command sequences took 8 min 49 s locally against 5 min 44 s in CI.
- `backend-tests` and `backend-services` grow with every slice. When one of them passes the budgets, it is split by files (§5.1, §6.3), in CI and `check.sh` together.
- ANL-001 adds about 10 minutes of work across the groups (§4.1). Its first run on this workflow is the next measurement.
- The product code's repeated canonical JSON and fingerprints (§4.4) remain a follow-up of their own.
