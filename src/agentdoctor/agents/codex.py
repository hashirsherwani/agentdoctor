"""Codex CLI adapter."""

from __future__ import annotations

import shlex
import shutil
import subprocess
from pathlib import Path

from agentdoctor.agents.base import AgentRunResult
from agentdoctor.agents.command import CommandAdapter, _text
from agentdoctor.models import EvalTask


class CodexAdapter(CommandAdapter):
    name = "codex"

    def __init__(self, command_template: str | None = None, *, timeout_seconds: int = 900) -> None:
        self.uses_default_command = command_template is None
        command = command_template or "codex exec {prompt}"
        super().__init__(command, timeout_seconds=timeout_seconds)

    def available(self) -> tuple[bool, str | None]:
        if not self.uses_default_command:
            return True, None
        if shutil.which("codex"):
            return True, None
        return False, "Codex CLI not found on PATH. Install Codex or pass --agent-command."

    def build_command(
        self,
        task: EvalTask,
        repo_dir: Path,
        run_dir: Path,
        prompt_file: Path,
    ) -> str:
        if not self.uses_default_command:
            return super().build_command(task, repo_dir, run_dir, prompt_file)
        prompt = prompt_file.read_text(encoding="utf-8")
        return f"codex exec {shlex.quote(prompt)}"

    def run_task(self, task: EvalTask, repo_dir: Path, run_dir: Path) -> AgentRunResult:
        if not self.uses_default_command:
            return super().run_task(task, repo_dir, run_dir)

        prompt_file = self.write_prompt_file(task, run_dir)
        prompt = prompt_file.read_text(encoding="utf-8")
        command = self.build_command(
            task=task,
            repo_dir=repo_dir,
            run_dir=run_dir,
            prompt_file=prompt_file,
        )
        try:
            completed = subprocess.run(
                ["codex", "exec", prompt],
                cwd=repo_dir,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                timeout=self.timeout_seconds,
                check=False,
            )
            return AgentRunResult(
                stdout=completed.stdout or "",
                stderr=completed.stderr or "",
                returncode=completed.returncode,
                command=command,
            )
        except FileNotFoundError:
            return AgentRunResult(
                stdout="",
                stderr="Codex CLI not found on PATH. Install Codex or pass --agent-command.",
                returncode=127,
                unavailable=True,
                command=command,
            )
        except subprocess.TimeoutExpired as exc:
            return AgentRunResult(
                stdout=_text(exc.stdout),
                stderr=_text(exc.stderr)
                or f"Codex command timed out after {self.timeout_seconds}s",
                returncode=124,
                command=command,
            )
