#!/usr/bin/env bash
# The checks for a docs-only change (D127): the backend test modules that read Markdown documents (the
# traceability matrices and their sources, building-model.md, dependencies.md, D081, MODEL-006). CI runs the
# same in its backend job when a pull request is docs-only. Every other change needs scripts/check.sh.
#
# Usage: scripts/check-docs.sh [BASE]
#   First refuses a change that is not docs-only: the committed and uncommitted changes since BASE (default:
#   the merge base with origin/main), plus untracked files, must all be documentation (scripts/docs-only.sh).
#
# A test module is selected when it names a Markdown file with a string literal ending in ".md" or imports a
# conftest constant ending in "_DOC" (conftest.BUILDING_MODEL_DOC). A new test that reads a Markdown document
# must do one of these, or a docs-only change could break it unseen until the next full run.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
trap 'echo; echo "✗ check-docs.sh failed" >&2' ERR
cd "$ROOT"

base="${1:-$(git merge-base origin/main HEAD)}"
echo "==> scope: docs-only since $(git rev-parse --short "$base")"
if ! { git diff --name-only --no-renames "$base"; git ls-files --others --exclude-standard; } | scripts/docs-only.sh; then
  echo "✗ not a docs-only change: run scripts/check.sh" >&2
  exit 1
fi

cd "$ROOT/backend"
echo
echo "==> backend: install (uv sync --locked)"
uv sync --locked
files="$(git grep -lE "\.md[\"']|_DOC([^A-Za-z0-9_]|$)" -- 'tests/test_*.py' 'tests/**/test_*.py')"
if [[ -z "$files" ]]; then
  echo "✗ no test module reads a Markdown document; the selection is broken" >&2
  exit 1
fi
echo
echo "==> backend: tests that read Markdown documents"
echo "$files"
# shellcheck disable=SC2086  # one path per word; test paths have no spaces
uv run pytest $files

echo
echo "✓ Docs checks passed."
