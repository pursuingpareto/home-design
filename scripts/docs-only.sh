#!/usr/bin/env bash
# Reads changed paths, one per line, on stdin, and exits 0 when the change is docs-only (D127): every path is
# Markdown under docs/, Markdown at the repository root (README.md, AGENTS.md), or a README.md anywhere.
# Anything else needs the full checks, including Markdown that ships with the code (the AI prompt in
# backend/src/homedesign/ai/prompts/). An empty list is not docs-only. Prints the first path that is not
# documentation on stderr.
set -euo pipefail

seen=0
while IFS= read -r path; do
  [[ -z "$path" ]] && continue
  seen=1
  case "$path" in
    docs/*.md | README.md | */README.md) ;;
    */*) echo "not docs-only: $path" >&2; exit 1 ;;
    *.md) ;;
    *) echo "not docs-only: $path" >&2; exit 1 ;;
  esac
done

if [[ $seen -eq 0 ]]; then
  echo "not docs-only: no changed paths" >&2
  exit 1
fi
