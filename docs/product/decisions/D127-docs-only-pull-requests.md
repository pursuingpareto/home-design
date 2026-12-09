# D127 — Docs-only pull requests run the docs checks only

**Status:** Confirmed (the product owner's choice of option B, 2026-12-09); implemented (`.github/workflows/ci.yml`, `scripts/docs-only.sh`, `scripts/ci-scope.sh`, `scripts/check-docs.sh`, `backend/tests/test_ci_scope.py`)  
**Date:** 2026-12-09  
**Scope:** The checks a pull request that changes only documentation must pass before `main` moves, locally and in CI.  
**Builds on:** the collaboration workflow in [AGENTS.md](../../../AGENTS.md) (CI before `main` moves; the ruleset on `main` requires the `backend`, `vectors`, `frontend`, and `e2e` checks), and [TEST-001](../../implementation/tasks/TEST-001.md) §8 (CI mirrors `scripts/check.sh`).

## Context

Every pull request ran every check: about 55 minutes for the backend job alone by VS-03's end, including for pull requests that only change Markdown, such as task drafts and decision records. The drafting half of each slice is almost all such changes. Some Markdown is not inert, though: tests read the acceptance-test documents and traceability matrices, `building-model.md`, `dependencies.md`, D081's template text, and MODEL-006's task file, and the AI prompt (`backend/src/homedesign/ai/prompts/proposal-1.md`) is Markdown that ships with the code.

## Decision

- **A change is docs-only** when every changed path is Markdown under `docs/`, Markdown at the repository root (such as `README.md` and `AGENTS.md`), or a `README.md` anywhere (`scripts/docs-only.sh`). Anything else is not docs-only: code, JSON under `docs/` (schemas, fixtures), the AI prompt, CI and scripts, and results files.
- **Its checks** are the backend test modules that read Markdown documents (`scripts/check-docs.sh`, about 30 s locally). A test module is selected when it names a Markdown file with a string literal ending in `.md`, or imports a `conftest` constant ending in `_DOC`. A new test that reads a Markdown document must follow that rule.
- **Locally,** `scripts/check-docs.sh` replaces `scripts/check.sh` for a docs-only change. It first refuses a change that is not docs-only (the changes since the merge base with `origin/main`, including uncommitted and untracked files).
- **In CI,** each job first runs `scripts/ci-scope.sh`. When a pull request's changes against its base (GitHub's merge commit, `HEAD^1..HEAD`) are docs-only, `backend` runs only `scripts/check-docs.sh`, and `vectors`, `frontend`, and `e2e` skip their steps and pass, so the pull request clears in a few minutes. Otherwise, and for `workflow_dispatch`, a checkout that is not a merge commit, or any error in the scope step, every check runs.
- **The flow is unchanged:** a branch, a pull request, CI, then `main` fast-forwarded to the checked commit. The ruleset on `main` is unchanged.

## Rationale

- `main` and `origin/main` stay equal, every change is checked before it lands, and every commit is on the remote; new sessions start from `main`.
- The jobs always run (no job-level `if`): a job skipped because a dependency failed would satisfy a required check, so the switch is per step, and an error in the scope step fails the job rather than skipping its checks.
- The scope is the whole pull request against its base, not its last commit, and renames count as a deletion and an addition, so code cannot reach `main` behind a docs-only last commit or a rename to `.md`. `test_ci_scope.py` tests these cases.

## Alternatives considered

- **Keep docs-only changes local and push them with the next code change** (the product owner's first proposal; option A): no CI change, but `main` runs ahead of `origin/main` between code changes, the work exists only on one machine unless a backup branch is pushed, and code pull requests carry unrelated documentation.
- **`paths-ignore` on the workflow:** a skipped workflow never reports the required checks, so the pull request could not merge.
- **A ruleset bypass for docs pushes to `main`:** weakens the ruleset for every push, code included.

## What this does not decide

- Making the full checks faster (for example running the backend tests in parallel), which is a task of its own.
