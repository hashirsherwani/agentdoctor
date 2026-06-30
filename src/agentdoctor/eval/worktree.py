"""Isolated workspaces for eval task execution."""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

EXCLUDED_COPY_DIRS = {
    ".git",
    ".agentdoctor/manual",
    ".agentdoctor/optimization",
    ".agentdoctor/runs",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "__pycache__",
    "node_modules",
    "venv",
}

HIDDEN_TEST_IGNORE = shutil.ignore_patterns(
    "__pycache__",
    "*.pyc",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".coverage",
    "coverage",
    "htmlcov",
)


@dataclass(frozen=True)
class Workspace:
    repo_dir: Path
    used_git_worktree: bool


def _repo_path(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _ignore_factory(root: Path, expose_hidden_tests: bool) -> Callable[[str, list[str]], set[str]]:
    def ignore(directory: str, names: list[str]) -> set[str]:
        current = Path(directory)
        ignored: set[str] = set()
        for name in names:
            candidate = current / name
            rel = _repo_path(root, candidate)
            if rel == ".agentdoctor/hidden" and not expose_hidden_tests:
                ignored.add(name)
            if any(rel == item or rel.startswith(f"{item}/") for item in EXCLUDED_COPY_DIRS):
                ignored.add(name)
            if candidate.is_file() and name.endswith(".pyc"):
                ignored.add(name)
        return ignored

    return ignore


def create_workspace(
    source_root: str | Path,
    run_dir: str | Path,
    *,
    expose_hidden_tests: bool = False,
) -> Workspace:
    """Create an isolated repo copy for automatic eval execution."""

    source = Path(source_root).resolve()
    destination = Path(run_dir).resolve() / "repo"
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    try:
        result = subprocess.run(
            ["git", "worktree", "add", "--detach", str(destination), "HEAD"],
            cwd=source,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        result = None

    if result is not None and result.returncode == 0:
        if not expose_hidden_tests:
            hidden = destination / ".agentdoctor" / "hidden"
            if hidden.exists():
                shutil.rmtree(hidden)
        return Workspace(repo_dir=destination, used_git_worktree=True)

    shutil.copytree(source, destination, ignore=_ignore_factory(source, expose_hidden_tests))
    return Workspace(repo_dir=destination, used_git_worktree=False)


def inject_hidden_tests(source_root: str | Path, repo_dir: str | Path) -> None:
    """Copy hidden tests into a workspace after the agent has produced a patch."""

    source_hidden = Path(source_root).resolve() / ".agentdoctor" / "hidden"
    if not source_hidden.exists():
        return
    destination_hidden = Path(repo_dir).resolve() / ".agentdoctor" / "hidden"
    if destination_hidden.exists():
        shutil.rmtree(destination_hidden)
    destination_hidden.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source_hidden, destination_hidden, ignore=HIDDEN_TEST_IGNORE)
