"""Validation helpers for eval task authoring."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from agentdoctor.eval.task_schema import load_tasks

PATH_TOKEN_RE = re.compile(r"[\w./\\-]+\.(?:py|js|ts|tsx|jsx|json|yml|yaml|toml|md)")


@dataclass(frozen=True)
class TaskValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_tasks(
    tasks_path: str | Path,
    *,
    repo_root: str | Path = ".",
    allow_missing: bool = False,
) -> TaskValidationReport:
    errors: list[str] = []
    warnings: list[str] = []
    try:
        tasks = load_tasks(tasks_path, split="all")
    except ValueError as exc:
        return TaskValidationReport(errors=[str(exc)])

    root = Path(repo_root)
    ids = [task.id for task in tasks]
    duplicate_ids = sorted({task_id for task_id in ids if ids.count(task_id) > 1})
    for task_id in duplicate_ids:
        errors.append(f"Duplicate task id: {task_id}")

    for task in tasks:
        if set(task.visible_tests) & set(task.hidden_tests):
            errors.append(f"{task.id}: hidden tests must not also be visible tests")
        for command in [*task.visible_tests, *task.hidden_tests]:
            if not isinstance(command, str) or not command.strip():
                errors.append(f"{task.id}: test commands must be non-empty strings")
            visible_hidden_reference = (
                ".agentdoctor/hidden" in command.replace("\\", "/")
                and command in task.visible_tests
            )
            if visible_hidden_reference:
                errors.append(f"{task.id}: visible tests must not reference hidden tests")
        for expected in task.expected_files:
            for forbidden in task.forbidden_files:
                if expected == forbidden:
                    warnings.append(f"{task.id}: expected file is also forbidden: {expected}")
        if not allow_missing:
            for command in [*task.visible_tests, *task.hidden_tests]:
                for token in PATH_TOKEN_RE.findall(command):
                    normalized = token.replace("\\", "/")
                    if "*" in normalized or normalized.startswith(".agentdoctor/hidden/"):
                        continue
                    if not (root / normalized).exists():
                        errors.append(f"{task.id}: referenced path does not exist: {normalized}")
    return TaskValidationReport(errors=errors, warnings=warnings)
