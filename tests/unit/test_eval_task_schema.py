from __future__ import annotations

from pathlib import Path

import yaml

from agentdoctor.eval.task_scaffold import scaffold_task
from agentdoctor.eval.task_schema import load_tasks
from agentdoctor.eval.task_validate import validate_tasks


def test_load_tasks_filters_split(tmp_path: Path) -> None:
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir()
    task = {
        "id": "fix_bug",
        "title": "Fix bug",
        "prompt": "Fix the bug.",
        "type": "bugfix",
        "difficulty": "easy",
        "split": "train",
        "visible_tests": ["pytest"],
        "success": {"visible_tests_pass": True},
    }
    (tasks_dir / "fix_bug.yml").write_text(yaml.safe_dump(task), encoding="utf-8")

    assert [loaded.id for loaded in load_tasks(tasks_dir, split="train")] == ["fix_bug"]
    assert load_tasks(tasks_dir, split="holdout") == []


def test_scaffolded_task_validates(tmp_path: Path) -> None:
    output = tmp_path / ".agentdoctor" / "tasks" / "task.yml"
    path = scaffold_task(
        title="Example agent reliability task",
        output=output,
        repo_root=tmp_path,
        visible_test="python visible_check.py",
    )

    assert path == output
    assert "Maintainers own this file" in (
        tmp_path / ".agentdoctor" / "hidden" / "test_example_agent_reliability_task.py"
    ).read_text(encoding="utf-8")
    report = validate_tasks(output, repo_root=tmp_path, allow_missing=True)
    assert report.ok, report.errors


def test_validator_rejects_hidden_test_as_visible(tmp_path: Path) -> None:
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir()
    task = {
        "id": "leaky_hidden",
        "title": "Leaky hidden",
        "prompt": "Do work.",
        "type": "bugfix",
        "difficulty": "easy",
        "visible_tests": ["pytest .agentdoctor/hidden/test_secret.py"],
        "hidden_tests": ["pytest .agentdoctor/hidden/test_secret.py"],
        "success": {"visible_tests_pass": True},
    }
    (tasks_dir / "leaky.yml").write_text(yaml.safe_dump(task), encoding="utf-8")

    report = validate_tasks(tasks_dir, repo_root=tmp_path, allow_missing=True)

    assert not report.ok
    assert any("hidden tests must not also be visible" in error for error in report.errors)
