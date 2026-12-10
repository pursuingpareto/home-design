#!/usr/bin/env bash
# Run every check CI runs (TEST-001 §8). Stops at the first failed step. The backend tests run in CI's groups, four of
# them side by side, then the budgets alone (TEST-006 §5.3).
#
# Usage (from anywhere in the repository):  scripts/check.sh
# Needs: uv, Node 22+, and a local PostgreSQL for the backend tests (see backend/README.md).

set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CURRENT="setup"
trap 'echo; echo "✗ check.sh failed during: ${CURRENT}" >&2' ERR

step() {
  CURRENT="$1"
  echo
  echo "==> ${CURRENT}"
}

step "backend: install (uv sync --locked)"
cd "$ROOT/backend"
uv sync --locked

# The backend tests in CI's groups (TEST-006 §5.3): four groups side by side as background pytest processes, each
# with its own log under backend/.check/ and, if it uses PostgreSQL, its own name-guarded database (homedesign_test
# itself, which a plain `uv run pytest` uses, is left alone); then the budgets alone, so their times are not taken
# on a loaded machine. tests/test_ci_workflow.py checks that these groups are .github/workflows/ci.yml's jobs.
step "backend: tests in four groups side by side (logs in backend/.check/)"
LOGS="$ROOT/backend/.check"
mkdir -p "$LOGS"
PG_BASE="${HOMEDESIGN_TEST_DATABASE_URL:-postgresql:///homedesign_test}"
BUDGETS=tests/test_budgets.py
NAMED=("$BUDGETS")
NAMES=()
PIDS=()
trap 'for pid in "${PIDS[@]:-}"; do [[ -n "$pid" ]] && kill "$pid" 2> /dev/null; done' EXIT

db_url() {  # PG_BASE with its database name replaced by $1, keeping any query string
  local base="${PG_BASE%%\?*}" query=""
  if [[ "$PG_BASE" == *\?* ]]; then query="?${PG_BASE#*\?}"; fi
  echo "${base%/*}/$1${query}"
}

group() {  # group <name> <database suffix, or - for none> [test files; none = every file no other group names]
  local name="$1" db="$2" url="$PG_BASE"
  shift 2
  local args=("$@")
  if [[ $# -eq 0 ]]; then
    args=()
    for file in "${NAMED[@]}"; do args+=("--ignore=$file"); done
  else
    NAMED+=("$@")
  fi
  if [[ "$db" != "-" ]]; then url="$(db_url "homedesign_test_$db")"; fi
  HOMEDESIGN_TEST_DATABASE_URL="$url" uv run pytest "${args[@]}" > "$LOGS/$name.log" 2>&1 &
  PIDS+=("$!")
  NAMES+=("$name")
  echo "    started $name (log: backend/.check/$name.log)"
}

group backend-sequences -         tests/integration/test_sequences.py
group backend-proposals proposals tests/integration/test_proposal_sequences.py tests/integration/test_reference_house.py
group backend-services  services  tests/test_proposals.py tests/test_impact.py tests/test_proposal_api.py
group backend-tests     rest

FAILED=()
for i in "${!PIDS[@]}"; do
  if wait "${PIDS[$i]}"; then
    echo "    ✓ ${NAMES[$i]} ($(tail -n 1 "$LOGS/${NAMES[$i]}.log" | sed -E 's/^=+ | =+$//g'))"
  else
    FAILED+=("${NAMES[$i]}")
  fi
done
PIDS=()
if [[ ${#FAILED[@]} -gt 0 ]]; then
  for name in "${FAILED[@]}"; do
    echo
    echo "---- $name: backend/.check/$name.log ----"
    cat "$LOGS/$name.log"
  done
  CURRENT="backend: tests, failed group(s): ${FAILED[*]} (logs in backend/.check/)"
  false
fi

step "backend: budgets alone (backend-budgets: $BUDGETS)"
uv run pytest "$BUDGETS"

step "backend: committed schemas are current"
uv run python -m homedesign.model.schema_export --check

step "backend: Reference House 001 fixture and template are current"
uv run python -m homedesign.timber.fixture --check

step "backend: frontend fixtures are current"
uv run python -m homedesign.api.ui_fixtures --check

step "vectors: the ECMAScript oracle reproduces the committed vectors"
cd "$ROOT"
node tests/vectors/jcs/generate.mjs > /dev/null
git diff --exit-code -- tests/vectors/

step "frontend: install (npm ci)"
cd "$ROOT/frontend"
npm ci --no-audit --no-fund

step "frontend: generated API types are current"
npm run -s check:api

step "frontend: type-check"
npm run -s typecheck

step "frontend: unit and component tests (Vitest)"
npm test --silent

step "frontend: production build"
npm run -s build

step "end to end (Playwright, Chromium)"
npx playwright test

echo
echo "✓ All checks passed."
