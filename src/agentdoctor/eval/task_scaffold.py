"""Create draft eval tasks and hidden-test templates."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from agentdoctor.models import Difficulty, EvalTask, Split, SuccessCriteria, TaskType


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", value.lower()).strip("_")
    return slug or "agentdoctor_task"


def scaffold_task(
    *,
    title: str,
    output: str | Path | None = None,
    repo_root: str | Path = ".",
    force: bool = False,
    visible_test: str = "pytest",
    create_hidden_template: bool = True,
) -> Path:
    """Write a valid draft eval task YAML file."""

    root = Path(repo_root)
    task_id = _slug(title)
    output_path = Path(output) if output else root / ".agentdoctor" / "tasks" / f"{task_id}.yml"
    if output_path.exists() and not force:
        msg = f"{output_path} already exists; pass --force to overwrite"
        raise ValueError(msg)
    task = EvalTask(
        id=task_id,
        title=title,
        prompt=(
            f"{title}\n\nMake a focused, repo-consistent change. Add or update regression "
            "tests and avoid generated, migration, and unrelated files."
        ),
        type=TaskType.bugfix,
        difficulty=Difficulty.medium,
        split=Split.train,
        visible_tests=[visible_test],
        hidden_tests=[f"pytest .agentdoctor/hidden/test_{task_id}.py"]
        if create_hidden_template
        else [],
        expected_files=[],
        allowed_files=[],
        forbidden_files=["generated/**", "**/generated/**", "migrations/**"],
        success=SuccessCriteria(risk_below=70),
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        yaml.safe_dump(task.model_dump(mode="json"), sort_keys=False),
        encoding="utf-8",
    )

    if create_hidden_template:
        hidden_path = root / ".agentdoctor" / "hidden" / f"test_{task_id}.py"
        if not hidden_path.exists() or force:
            hidden_path.parent.mkdir(parents=True, exist_ok=True)
            hidden_path.write_text(
                "\n".join(
                    [
                        "# AgentDoctor hidden-test template.",
                        "# Maintainers own this file. Replace these comments with real",
                        "# regression tests before relying on this task for grading.",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
    return output_path
