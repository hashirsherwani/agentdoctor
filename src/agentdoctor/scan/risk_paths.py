"""Generated, public API, dangerous, and instruction path detection."""

from __future__ import annotations

from fnmatch import fnmatch
from pathlib import Path

from agentdoctor.config import (
    DEFAULT_DANGEROUS_PATHS,
    DEFAULT_GENERATED_PATHS,
    DEFAULT_PUBLIC_API_PATHS,
)
from agentdoctor.scan.files import to_repo_path

INSTRUCTION_PATTERNS = [
    "AGENTS.md",
    "CLAUDE.md",
    ".github/copilot-instructions.md",
    ".github/instructions/*.instructions.md",
    ".github/instructions/**/*.instructions.md",
    "GEMINI.md",
    ".cursorrules",
    ".cursor/rules/*",
]


def matches_pattern(path: str, pattern: str) -> bool:
    return fnmatch(path, pattern) or Path(path).match(pattern)


def _matching_paths(files: list[Path], root: Path, patterns: list[str]) -> list[str]:
    matches: set[str] = set()
    for file in files:
        rel = to_repo_path(root, file)
        if any(matches_pattern(rel, pattern) for pattern in patterns):
            matches.add(rel)
    return sorted(matches)


def detect_generated_paths(root: Path, files: list[Path]) -> list[str]:
    return _matching_paths(files, root, DEFAULT_GENERATED_PATHS)


def detect_public_api_paths(root: Path, files: list[Path]) -> list[str]:
    return _matching_paths(files, root, DEFAULT_PUBLIC_API_PATHS)


def detect_dangerous_paths(root: Path, files: list[Path]) -> list[str]:
    return _matching_paths(files, root, DEFAULT_DANGEROUS_PATHS)


def detect_instruction_files(root: Path, files: list[Path]) -> list[str]:
    return _matching_paths(files, root, INSTRUCTION_PATTERNS)
