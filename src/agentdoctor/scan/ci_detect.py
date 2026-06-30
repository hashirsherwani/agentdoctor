"""GitHub Actions workflow detection."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from agentdoctor.scan.files import to_repo_path


class WorkflowCommand(BaseModel):
    """A shell command extracted from a GitHub Actions workflow."""

    command: str
    workflow: str


def detect_ci_files(root: Path) -> list[str]:
    workflow_dir = root / ".github" / "workflows"
    if not workflow_dir.exists():
        return []
    workflows = [
        path
        for pattern in ("*.yml", "*.yaml")
        for path in workflow_dir.glob(pattern)
        if path.is_file()
    ]
    return sorted(to_repo_path(root, path) for path in workflows)


def _collect_run_steps(node: Any) -> list[str]:
    commands: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "run" and isinstance(value, str):
                commands.extend(line.strip() for line in value.splitlines() if line.strip())
            else:
                commands.extend(_collect_run_steps(value))
    elif isinstance(node, list):
        for item in node:
            commands.extend(_collect_run_steps(item))
    return commands


def extract_workflow_command_records(root: Path) -> list[WorkflowCommand]:
    records: list[WorkflowCommand] = []
    seen: set[tuple[str, str]] = set()
    for rel_path in detect_ci_files(root):
        workflow = root / rel_path
        try:
            data = yaml.safe_load(workflow.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError, UnicodeDecodeError):
            continue
        for command in _collect_run_steps(data):
            key = (command, rel_path)
            if key not in seen:
                records.append(WorkflowCommand(command=command, workflow=rel_path))
                seen.add(key)
    return records


def extract_workflow_commands(root: Path) -> list[str]:
    commands: list[str] = []
    for record in extract_workflow_command_records(root):
        if record.command not in commands:
            commands.append(record.command)
    return commands
