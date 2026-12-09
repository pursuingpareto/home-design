"""D127: which pull requests are docs-only. `scripts/docs-only.sh` classifies paths; `scripts/ci-scope.sh` applies it to
a pull request's merge commit in CI. A wrong "docs-only" would skip every check but the docs tests, so the cases that
must run everything are tested here: code anywhere in the pull request (not only its last commit), Markdown that ships
with the code, renames, other events, and a checkout that is not a merge commit."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_ONLY = REPO_ROOT / "scripts" / "docs-only.sh"
CI_SCOPE = REPO_ROOT / "scripts" / "ci-scope.sh"


def docs_only(*paths: str) -> bool:
    return subprocess.run([DOCS_ONLY], input="".join(f"{p}\n" for p in paths), text=True, capture_output=True).returncode == 0


@pytest.mark.parametrize("paths", [
    ("docs/product/decisions/D127-docs-only-pull-requests.md",),
    ("docs/implementation/roadmap.md", "docs/implementation/tasks/TEST-004.md"),
    ("README.md", "AGENTS.md", "backend/README.md", "tests/README.md"),
])
def test_documentation_is_docs_only(paths):
    assert docs_only(*paths)


@pytest.mark.parametrize("paths", [
    (),  # nothing changed
    ("backend/src/homedesign/ai/prompts/proposal-1.md",),  # Markdown that ships with the code
    ("docs/architecture/schemas/artifacts.v1.schema.json",),
    ("docs/reference-projects/vermont-timber-house/fixture.snapshot.json",),
    ("docs/implementation/roadmap.md", ".github/workflows/ci.yml"),
    ("docs/implementation/roadmap.md", "scripts/docs-only.sh"),
    ("tests/evaluation/runs/2026-12-08-claude-opus-5-5.json",),
    ("frontend/src/notes.md",),
    ("docs/notes.txt",),
])
def test_anything_else_needs_every_check(paths):
    assert not docs_only(*paths)


def git(repo: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", *args], cwd=repo, env=env, text=True, capture_output=True, check=True).stdout


def commit(repo: Path, files: dict[str, str | None], message: str) -> None:
    for name, text in files.items():
        path = repo / name
        if text is None:
            git(repo, "rm", "-q", name)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        git(repo, "add", name)
    git(repo, "commit", "-q", "-m", message)


def scope(repo: Path, tmp_path: Path, event: str = "pull_request") -> str:
    output = tmp_path / "github_output"
    output.write_text("")
    env = {**os.environ, "GITHUB_EVENT_NAME": event, "GITHUB_OUTPUT": str(output)}
    subprocess.run([CI_SCOPE], cwd=repo, env=env, text=True, capture_output=True, check=True)
    return output.read_text().strip()


def pull_request(tmp_path: Path, *commits: dict[str, str | None], merge: bool = True) -> Path:
    """A base branch, a pull request branch with `commits`, and GitHub's merge commit checked out."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    commit(repo, {"docs/a.md": "a\n", "backend/app.py": "x = 1\n"}, "base")
    git(repo, "switch", "-q", "-c", "pr")
    for number, files in enumerate(commits):
        commit(repo, files, f"pr {number}")
    git(repo, "switch", "-q", "main")
    commit(repo, {"docs/other.md": "moved on\n"}, "base moved")  # the base has moved, so the merge is a true merge
    if merge:
        git(repo, "merge", "-q", "--no-ff", "-m", "merge", "pr")
    else:
        git(repo, "switch", "-q", "pr")
    return repo


def test_ci_scope_on_pull_requests(tmp_path):
    cases = {
        "docs": ([{"docs/a.md": "b\n"}, {"README.md": "r\n"}], "docs_only=true"),
        "code, then docs": ([{"backend/app.py": "x = 2\n"}, {"docs/a.md": "b\n"}], "docs_only=false"),
        "a code file renamed to Markdown": ([{"backend/app.py": None, "docs/app.md": "x = 1\n"}], "docs_only=false"),
        "the prompt": ([{"backend/src/homedesign/ai/prompts/proposal-1.md": "p\n"}], "docs_only=false"),
    }
    for name, (commits, expected) in cases.items():
        case = tmp_path / name.replace(" ", "-").replace(",", "")
        case.mkdir()
        assert scope(pull_request(case, *commits), case) == expected, name


def test_ci_scope_runs_everything_otherwise(tmp_path):
    repo = pull_request(tmp_path, {"docs/a.md": "b\n"})
    assert scope(repo, tmp_path, event="workflow_dispatch") == "docs_only=false"
    assert scope(repo, tmp_path, event="push") == "docs_only=false"
    other = tmp_path / "not-a-merge"
    other.mkdir()
    assert scope(pull_request(other, {"docs/a.md": "b\n"}, merge=False), other) == "docs_only=false"  # HEAD^1 is not the base


def test_check_docs_selects_the_tests_that_read_markdown():
    """The selection rule in scripts/check-docs.sh finds the known readers of Markdown documents."""
    found = subprocess.run(["git", "grep", "-lE", "\\.md[\"']|_DOC([^A-Za-z0-9_]|$)", "--", "tests/test_*.py", "tests/**/test_*.py"],
                           cwd=REPO_ROOT / "backend", text=True, capture_output=True, check=True).stdout.split()
    assert {"tests/test_traceability.py", "tests/test_catalog_doc.py", "tests/test_commands.py", "tests/test_wall_rule.py",
            "tests/test_walls_model.py", "tests/test_ci_scope.py"} <= set(found)
