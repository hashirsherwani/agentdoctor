"""Eval task YAML loading and validation."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from agentdoctor.models import EvalTask, Split


def _task_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    if not path.exists():
        return []
    return sorted([*path.glob("*.yml"), *path.glob("*.yaml")])


def load_tasks(path: str | Path, split: str = "all") -> list[EvalTask]:
    """Load eval tasks from a YAML file or directory."""

    task_path = Path(path)
    selected_split = Split(split)
    tasks: list[EvalTask] = []
    errors: list[str] = []
    for file_path in _task_files(task_path):
        try:
            raw = yaml.safe_load(file_path.read_text(encoding="utf-8")) or {}
            task = EvalTask.model_validate(raw)
        except (OSError, ValidationError, yaml.YAMLError, ValueError) as exc:
            errors.append(f"{file_path}: {exc}")
            continue
        if selected_split == Split.all or task.split in {Split.all, selected_split.value}:
            tasks.append(task)

    if errors:
        joined = "\n".join(errors)
        msg = f"Invalid eval task file(s):\n{joined}"
        raise ValueError(msg)
    seen: set[str] = set()
    duplicates: set[str] = set()
    for task in tasks:
        if task.id in seen:
            duplicates.add(task.id)
        seen.add(task.id)
    if duplicates:
        msg = f"Duplicate eval task id(s): {', '.join(sorted(duplicates))}"
        raise ValueError(msg)
    return tasks


def find_task(path: str | Path, task_id: str) -> EvalTask:
    """Load one task by id."""

    for task in load_tasks(path, split="all"):
        if task.id == task_id:
            return task
    msg = f"Task {task_id!r} was not found in {Path(path)}"
    raise ValueError(msg)
