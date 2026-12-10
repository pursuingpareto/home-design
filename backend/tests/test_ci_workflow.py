"""TEST-006 §6.4: the backend tests' split into CI jobs drops nothing, and the gate the ruleset requires sees every job.

`.github/workflows/ci.yml` is read as text (no YAML parser is installed; these checks need only job names, `needs`,
job-level `if`, the first steps, and pytest's arguments). `problems` returns what is wrong with a workflow and
`scripts/check.sh`; the committed files must have none, and each way of breaking the split must be found.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND = REPO_ROOT / "backend"
CI = REPO_ROOT / ".github" / "workflows" / "ci.yml"
CHECK = REPO_ROOT / "scripts" / "check.sh"
GATE, CATCH_ALL = "backend", "backend-tests"


def jobs(ci: str) -> dict[str, str]:
    """Each job's name and its block of lines."""
    body = ci.split("\njobs:\n", 1)[1]
    parts = re.split(r"(?m)^  ([a-z0-9-]+):\n", body)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def job_level(block: str, key: str) -> str | None:
    match = re.search(rf"(?m)^    {key}:(.*)$", block)
    return match.group(1).strip() if match else None


def steps(block: str) -> list[str]:
    return re.split(r"(?m)^      - ", block.split("\n    steps:\n", 1)[1])[1:] if "\n    steps:\n" in block else []


def pytest_args(block: str) -> list[str] | None:
    """The arguments of the job's `uv run pytest` step (a folded `>-` run is joined), or None if it has none."""
    for step in steps(block):
        text = " ".join(line.strip() for line in step.splitlines())
        if "uv run pytest" in text:
            return text.split("uv run pytest", 1)[1].split()
    return None


def check_groups(check: str) -> dict[str, list[str]]:
    """scripts/check.sh's groups: `group <name> <database> [files]` lines, and the budgets run alone."""
    groups = {m.group(1): m.group(2).split()[1:] for m in re.finditer(r"(?m)^group (\S+)[ \t]+(.*)$", check)}
    budgets = re.search(r"(?m)^BUDGETS=(\S+)$", check)
    if budgets:
        groups["backend-budgets"] = [budgets.group(1)]
    return groups


def problems(ci: str, check: str) -> list[str]:
    found: list[str] = []
    all_jobs = jobs(ci)
    groups = {name: block for name, block in all_jobs.items() if name.startswith("backend-")}

    # Every file a named group runs exists, no file is in two groups, and the catch-all ignores exactly those files.
    named: dict[str, str] = {}
    for name, block in groups.items():
        if name == CATCH_ALL:
            continue
        args = pytest_args(block) or []
        files = [a for a in args if a.startswith("tests/")]
        if not files or len(files) != len(args):
            found.append(f"{name} must name its test files and nothing else: {args}")
        for file in files:
            if not (BACKEND / file).is_file():
                found.append(f"{name} names {file}, which does not exist")
            if file in named:
                found.append(f"{file} is in {named[file]} and {name}")
            named[file] = name
    catch_all = pytest_args(groups.get(CATCH_ALL, "")) or []
    ignored = {a.removeprefix("--ignore=") for a in catch_all if a.startswith("--ignore=")}
    if CATCH_ALL not in groups or len(ignored) != len(catch_all):
        found.append(f"{CATCH_ALL} must run every file the other groups do not name, with only --ignore= arguments: {catch_all}")
    for file in sorted(set(named) - ignored):
        found.append(f"{file} ({named[file]}) is not ignored by {CATCH_ALL}, so it would run twice")
    for file in sorted(ignored - set(named)):
        found.append(f"{CATCH_ALL} ignores {file}, which no group runs")

    # The gate needs every backend-* job, always runs, and passes only if every result is success (§6.1).
    gate = all_jobs.get(GATE, "")
    needs = set(re.findall(r"[a-z0-9-]+", job_level(gate, "needs") or ""))
    if needs != set(groups):
        found.append(f"the gate needs {sorted(needs)}, not every backend-* job {sorted(groups)}")
    if job_level(gate, "if") != "always()":
        found.append("the gate must have `if: always()`")
    if "all(.[]; .result == \"success\")" not in gate or "toJSON(needs)" not in gate:
        found.append("the gate must check that every needed job's result is success")

    # D127: every other job runs ci-scope.sh first, after checkout, and has no job-level `if`; §5.2: nothing else waits.
    for name, block in all_jobs.items():
        if name == GATE:
            continue
        first = steps(block)[:2]
        if len(first) < 2 or "uses: actions/checkout@" not in first[0] or "run: scripts/ci-scope.sh" not in first[1]:
            found.append(f"{name} must start with checkout and then scripts/ci-scope.sh")
        if job_level(block, "if") is not None:
            found.append(f"{name} has a job-level `if` (D127)")
        if job_level(block, "needs") is not None:
            found.append(f"{name} has `needs`; only the gate waits for other jobs (TEST-006 §5.2)")
    if "continue-on-error" in ci:
        found.append("no step or job may continue on error (TEST-001 §8)")

    # scripts/check.sh runs the same groups with the same files (§5.3).
    local = check_groups(check)
    if set(local) != set(groups):
        found.append(f"scripts/check.sh's groups {sorted(local)} are not CI's {sorted(groups)}")
    for name, files in local.items():
        expected = [] if name == CATCH_ALL else [a for a in (pytest_args(groups.get(name, "")) or []) if a.startswith("tests/")]
        if name in groups and files != expected:
            found.append(f"scripts/check.sh's {name} runs {files}, CI's runs {expected}")
    return found


def test_the_committed_workflow_and_check_sh_agree():
    assert problems(CI.read_text(), CHECK.read_text()) == []


def test_every_file_runs_in_exactly_one_group():
    """The five groups together are the whole suite: every test file is named once, or left to the catch-all."""
    all_jobs = jobs(CI.read_text())
    named = [a for name, block in all_jobs.items() if name.startswith("backend-") and name != CATCH_ALL
             for a in pytest_args(block) or []]
    assert len(named) == len(set(named))
    assert set(named) <= {str(p.relative_to(BACKEND)) for p in (BACKEND / "tests").rglob("test_*.py")}


IGNORES = "--ignore=tests/test_proposal_api.py"


@pytest.mark.parametrize(("change", "expect"), [
    (lambda ci, sh: (ci.replace(f"\n          {IGNORES}", ""), sh), "is not ignored by backend-tests"),
    (lambda ci, sh: (ci.replace(", backend-tests]", "]"), sh), "not every backend-* job"),
    (lambda ci, sh: (ci.replace("    if: always()\n", ""), sh), "`if: always()`"),
    (lambda ci, sh: (ci.replace(".result == \"success\"", ".result != \"failure\""), sh), "every needed job's result is success"),
    (lambda ci, sh: (ci.replace("  backend-sequences:\n", "  backend-sequences:\n    if: github.event_name == 'pull_request'\n"), sh),
     "backend-sequences has a job-level `if`"),
    (lambda ci, sh: (ci.replace("  e2e:\n", "  e2e:\n    needs: [backend, frontend]\n"), sh), "e2e has `needs`"),
    (lambda ci, sh: (ci.replace("        run: scripts/ci-scope.sh\n", "        run: 'true'\n", 1), sh), "must start with checkout and then scripts/ci-scope.sh"),
    (lambda ci, sh: (ci.replace("tests/test_impact.py tests/test_proposal_api.py", "tests/test_impact.py tests/test_proposal_api.py tests/test_budgets.py"), sh),
     "tests/test_budgets.py is in"),
    (lambda ci, sh: (ci.replace("run: uv run pytest tests/integration/test_sequences.py", "run: uv run pytest tests/integration/test_sequence.py"), sh),
     "does not exist"),
    (lambda ci, sh: (ci + "\n  backend-extra:\n    runs-on: ubuntu-latest\n    steps:\n      - run: uv run pytest tests/test_api.py\n", sh),
     "not every backend-* job"),
    (lambda ci, sh: (ci, sh.replace(" tests/test_proposal_api.py\n", "\n")), "scripts/check.sh's backend-services runs"),
    (lambda ci, sh: (ci, sh.replace("group backend-sequences", "group backend-seq")), "scripts/check.sh's groups"),
    (lambda ci, sh: (ci.replace("    runs-on: ubuntu-latest\n", "    runs-on: ubuntu-latest\n    continue-on-error: true\n", 1), sh),
     "continue on error"),
], ids=["file-not-ignored", "gate-misses-a-job", "gate-without-always", "gate-looks-for-failure", "group-with-if",
        "e2e-waits", "no-scope-step", "file-in-two-groups", "missing-file", "group-outside-gate", "check-sh-files", "check-sh-names",
        "continue-on-error"])
def test_a_broken_split_is_found(change, expect):
    ci, sh = change(CI.read_text(), CHECK.read_text())
    assert ci != CI.read_text() or sh != CHECK.read_text(), "the change did not apply"
    found = problems(ci, sh)
    assert any(expect in p for p in found), found
