from __future__ import annotations

import sys
from pathlib import Path

from agentdoctor.eval.runner import run_eval


def test_command_adapter_eval_writes_agent_artifacts(tmp_path: Path) -> None:
    repo_dir = tmp_path / "repo"
    output_dir = tmp_path / "runs"
    repo_dir.mkdir()

    summary = run_eval(
        root=repo_dir,
        tasks_path=Path("tests/fixtures/tasks"),
        agent="command",
        agent_command=(
            f'"{sys.executable}" "'
            f'{Path("tests/fixtures/fake_agent.py").resolve()}" '
            "{prompt_file} {repo_dir}"
        ),
        output=output_dir,
    )

    task_dir = output_dir / "fake_agent_task"
    assert summary.tasks_total == 1
    assert summary.tasks_passed == 1
    assert "wrote .agentdoctor_fake_result.txt" in (
        task_dir / "agent_stdout.log"
    ).read_text(encoding="utf-8")
    assert "command" in (task_dir / "agent_result.json").read_text(encoding="utf-8")
    assert ".agentdoctor_fake_result.txt" in (task_dir / "diff.patch").read_text(
        encoding="utf-8"
    )
