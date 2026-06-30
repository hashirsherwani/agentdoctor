"""Manual eval adapter."""

from __future__ import annotations

from pathlib import Path

from agentdoctor.agents.base import AgentRunResult, BaseAgentAdapter
from agentdoctor.models import EvalTask


class ManualAdapter(BaseAgentAdapter):
    name = "manual"

    def run_task(self, task: EvalTask, repo_dir: Path, run_dir: Path) -> AgentRunResult:
        message = (
            "Manual eval mode does not run an agent automatically.\n"
            f"Task {task.id}: {task.title}\n"
            "Use `agentdoctor task checkout` to inspect the prompt, run your agent in the "
            "active repo, then use `agentdoctor task grade` with --diff or --patch.\n"
        )
        self.write_prompt_file(task, run_dir)
        return AgentRunResult(stdout=message, stderr="", returncode=2, unavailable=True)
