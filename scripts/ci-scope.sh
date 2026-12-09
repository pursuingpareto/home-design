#!/usr/bin/env bash
# CI only (D127): writes docs_only=true or docs_only=false to $GITHUB_OUTPUT. True only for a pull request whose
# changes against its base are all documentation (scripts/docs-only.sh). On a pull_request event the checkout is
# GitHub's merge commit, whose first parent is the base branch's tip, so HEAD^1..HEAD is exactly what the pull
# request changes (the checkout needs fetch-depth: 2). Anything else, including an error, gives false, so a job
# never skips its checks by mistake.
set -uo pipefail

docs_only=false
if [[ "${GITHUB_EVENT_NAME:-}" == "pull_request" ]] && git rev-parse -q --verify 'HEAD^2' > /dev/null; then
  if git diff --name-only --no-renames 'HEAD^1' HEAD | "$(dirname "${BASH_SOURCE[0]}")/docs-only.sh"; then
    docs_only=true
  fi
fi
echo "docs_only=$docs_only"
echo "docs_only=$docs_only" >> "${GITHUB_OUTPUT:-/dev/null}"
