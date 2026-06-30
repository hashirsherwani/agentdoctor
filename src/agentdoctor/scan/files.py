"""Shared filesystem helpers for repository scanning."""

from __future__ import annotations

from pathlib import Path

IGNORED_DIRS = {
    ".agentdoctor/runs",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "__pycache__",
    "node_modules",
    "venv",
}


def to_repo_path(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def iter_repo_files(root: Path) -> list[Path]:
    """Return repo files while skipping common large/generated directories."""

    files: list[Path] = []
    for path in root.rglob("*"):
        rel = to_repo_path(root, path)
        if path.is_dir():
            continue
        if any(rel == ignored or rel.startswith(f"{ignored}/") for ignored in IGNORED_DIRS):
            continue
        if any(part in IGNORED_DIRS for part in path.relative_to(root).parts):
            continue
        files.append(path)
    return sorted(files)


def has_file(root: Path, name: str) -> bool:
    return (root / name).is_file()
