"""Generic command adapter."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from agentdoctor.agents.base import AgentRunResult, BaseAgentAdapter
from agentdoctor.models import EvalTask


def _text(value: bytes | str | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode(errors="replace")
    return value


class CommandAdapter(BaseAgentAdapter):
    name = "command"

    def __init__(self, command_template: str, *, timeout_seconds: int = 900) -> None:
        if not command_template.strip():
            msg = "agent command template must not be blank"
            raise ValueError(msg)
        self.command_template = command_template
        self.timeout_seconds = timeout_seconds

    def build_command(
        self,
        task: EvalTask,
        repo_dir: Path,
        run_dir: Path,
        prompt_file: Path,
    ) -> str:
        """Expand supported command placeholders for a task run."""

        values = {
            "prompt_file": str(prompt_file.resolve()),
            "repo_dir": str(repo_dir.resolve()),
            "task_id": task.id,
            "run_dir": str(run_dir.resolve()),
        }
        try:
            return self.command_template.format(**values)
        except KeyError as exc:
            valid = ", ".join(f"{{{key}}}" for key in sorted(values))
            msg = (
                f"Unsupported agent command placeholder {{{exc.args[0]}}}. "
                f"Valid placeholders: {valid}"
            )
            raise ValueError(msg) from exc

    def build_env(
        self,
        task: EvalTask,
        repo_dir: Path,
        run_dir: Path,
        prompt_file: Path,
    ) -> dict[str, str]:
        """Return the execution environment passed to the agent command."""

        env = os.environ.copy()
        env.update(
            {
                "AGENTDOCTOR_PROMPT_FILE": str(prompt_file.resolve()),
                "AGENTDOCTOR_REPO_DIR": str(repo_dir.resolve()),
                "AGENTDOCTOR_TASK_ID": task.id,
                "AGENTDOCTOR_RUN_DIR": str(run_dir.resolve()),
            }
        )
        return env

    def run_task(self, task: EvalTask, repo_dir: Path, run_dir: Path) -> AgentRunResult:
        prompt_file = self.write_prompt_file(task, run_dir)
        command = self.build_command(
            task=task,
            repo_dir=repo_dir,
            run_dir=run_dir,
            prompt_file=prompt_file,
        )
        env = self.build_env(task, repo_dir, run_dir, prompt_file)
        try:
            completed = subprocess.run(
                command,
                cwd=repo_dir,
                shell=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                timeout=self.timeout_seconds,
                env=env,
                check=False,
            )
            return AgentRunResult(
                stdout=completed.stdout or "",
                stderr=completed.stderr or "",
                returncode=completed.returncode,
                command=command,
            )
        except subprocess.TimeoutExpired as exc:
            return AgentRunResult(
                stdout=_text(exc.stdout),
                stderr=_text(exc.stderr)
                or f"Agent command timed out after {self.timeout_seconds}s",
                returncode=124,
                command=command,
            )
