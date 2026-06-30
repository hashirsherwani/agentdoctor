"""Unified diff parsing helpers."""

from __future__ import annotations

import subprocess
from pathlib import Path

from unidiff import PatchSet  # type: ignore[import-untyped]
from unidiff.errors import UnidiffParseError  # type: ignore[import-untyped]

from agentdoctor.models import ChangedFile, ChangeStatus

IGNORED_ARTIFACT_DIRS = {
    ".agentdoctor/hidden",
    ".agentdoctor/runs",
    ".agentdoctor/manual",
    ".agentdoctor/optimization",
    ".pytest_cache",
}


def is_ignored_artifact_path(path: str) -> bool:
    """Return whether a repo-relative path is eval/generated noise."""

    normalized = path.replace("\\", "/").lstrip("/")
    if normalized in {"dev/null", "/dev/null"}:
        return False
    if normalized.endswith(".pyc"):
        return True
    parts = normalized.split("/")
    if "__pycache__" in parts:
        return True
    return any(
        normalized == ignored or normalized.startswith(f"{ignored}/")
        for ignored in IGNORED_ARTIFACT_DIRS
    )


def _status_for_file(file_patch: object) -> ChangeStatus:
    if getattr(file_patch, "is_binary_file", False):
        return ChangeStatus.binary
    if getattr(file_patch, "is_added_file", False):
        return ChangeStatus.added
    if getattr(file_patch, "is_removed_file", False):
        return ChangeStatus.deleted
    if getattr(file_patch, "is_rename", False):
        return ChangeStatus.renamed
    return ChangeStatus.modified


def _clean_path(path: str) -> str:
    if path in {"/dev/null", "dev/null"}:
        return path
    for prefix in ("a/", "b/"):
        if path.startswith(prefix):
            return path[len(prefix) :]
    return path


def _file_patch_paths(file_patch: object) -> tuple[str, str]:
    return (
        _clean_path(str(file_patch.source_file)),
        _clean_path(str(file_patch.target_file)),
    )


def filter_patch_text(patch_text: str) -> str:
    """Remove eval/generated artifact file sections from a unified diff."""

    if not patch_text.strip():
        return ""
    try:
        patch_set = PatchSet(patch_text.splitlines(keepends=True))
    except UnidiffParseError as exc:
        msg = f"Could not parse patch: {exc}"
        raise ValueError(msg) from exc

    chunks: list[str] = []
    for file_patch in patch_set:
        old_path, new_path = _file_patch_paths(file_patch)
        paths = [path for path in (old_path, new_path) if path not in {"/dev/null", "dev/null"}]
        if paths and all(is_ignored_artifact_path(path) for path in paths):
            continue
        chunks.append(str(file_patch))
    return "".join(chunks)


def parse_patch_text(patch_text: str) -> list[ChangedFile]:
    """Parse unified diff text into stable changed-file summaries."""

    if not patch_text.strip():
        return []

    try:
        patch_set = PatchSet(patch_text.splitlines(keepends=True))
    except UnidiffParseError as exc:
        msg = f"Could not parse patch: {exc}"
        raise ValueError(msg) from exc
    changed: list[ChangedFile] = []
    for file_patch in patch_set:
        status = _status_for_file(file_patch)
        old_path, new_path = _file_patch_paths(file_patch)
        path = old_path if status == ChangeStatus.deleted else new_path
        if is_ignored_artifact_path(path):
            continue
        hunks: list[str] = []
        for hunk in file_patch:
            header = (
                f"@@ -{hunk.source_start},{hunk.source_length} "
                f"+{hunk.target_start},{hunk.target_length} @@"
            )
            lines = [header]
            lines.extend(str(line) for line in hunk)
            hunks.append("".join(lines))

        changed.append(
            ChangedFile(
                path=path,
                old_path=old_path if status == ChangeStatus.renamed else None,
                status=status,
                additions=sum(1 for hunk in file_patch for line in hunk if line.is_added),
                deletions=sum(1 for hunk in file_patch for line in hunk if line.is_removed),
                is_binary=status == ChangeStatus.binary,
                hunks=hunks,
            )
        )
    return changed


def read_patch_file(path: str | Path) -> list[ChangedFile]:
    """Read and parse a patch file."""

    return parse_patch_text(Path(path).read_text(encoding="utf-8"))


def list_untracked_files(root: str | Path = ".") -> list[str]:
    """Return untracked git paths using porcelain output."""

    try:
        result = subprocess.run(
            ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
            cwd=Path(root),
            check=False,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
        )
    except FileNotFoundError as exc:
        msg = "git executable was not found; use --patch or install git to score --diff ranges"
        raise ValueError(msg) from exc
    if result.returncode != 0:
        message = (
            (result.stderr or "").strip()
            or "git status failed while checking untracked files"
        )
        raise ValueError(message)

    paths: list[str] = []
    for record in (result.stdout or "").split("\0"):
        if record.startswith("?? "):
            path = record[3:].replace("\\", "/")
            if not is_ignored_artifact_path(path):
                paths.append(path)
    return sorted(paths)


def untracked_files_as_added(
    paths: list[str],
    root: str | Path = ".",
) -> list[ChangedFile]:
    """Represent untracked files as added-file summaries for risk scoring."""

    root_path = Path(root)
    changed: list[ChangedFile] = []
    for path in sorted(set(paths)):
        if is_ignored_artifact_path(path):
            continue
        file_path = root_path / path
        if not file_path.is_file():
            continue
        data = file_path.read_bytes()
        is_binary = b"\0" in data
        additions = 0 if is_binary else len(data.decode("utf-8", errors="replace").splitlines())
        changed.append(
            ChangedFile(
                path=path.replace("\\", "/"),
                status=ChangeStatus.added,
                additions=additions,
                deletions=0,
                is_binary=is_binary,
            )
        )
    return changed


def parse_git_diff(
    diff_range: str,
    root: str | Path = ".",
    *,
    include_untracked: bool = False,
) -> list[ChangedFile]:
    """Run git diff for a range and parse the resulting patch."""

    try:
        result = subprocess.run(
            ["git", "diff", "--binary", diff_range],
            cwd=Path(root),
            check=False,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
        )
    except FileNotFoundError as exc:
        msg = "git executable was not found; use --patch or install git to score --diff ranges"
        raise ValueError(msg) from exc
    if result.returncode != 0:
        message = (result.stderr or "").strip() or f"git diff failed for range {diff_range!r}"
        raise ValueError(message)
    changed_files = parse_patch_text(result.stdout or "")
    if not include_untracked:
        return changed_files

    tracked_paths = {file.path.replace("\\", "/") for file in changed_files}
    untracked_paths = [
        path for path in list_untracked_files(root) if path.replace("\\", "/") not in tracked_paths
    ]
    return [*changed_files, *untracked_files_as_added(untracked_paths, root)]
