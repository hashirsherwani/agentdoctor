"""Base interfaces for eval agent adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agentdoctor.models import EvalTask


@dataclass(frozen=True)
class AgentRunResult:
    """Structured result returned by every agent adapter."""

    stdout: str
    stderr: str
    returncode: int
    unavailable: bool = False
    command: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "stdout", self.stdout or "")
        object.__setattr__(self, "stderr", self.stderr or "")

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.unavailable

    def to_dict(self) -> dict[str, Any]:
        return {
            "stdout": self.stdout,
            "stderr": self.stderr,
            "returncode": self.returncode,
            "unavailable": self.unavailable,
            "ok": self.ok,
            "command": self.command,
        }


class BaseAgentAdapter(ABC):
    """Common adapter contract used by the eval runner."""

    name = "base"

    def available(self) -> tuple[bool, str | None]:
        return True, None

    def write_prompt_file(self, task: EvalTask, run_dir: Path) -> Path:
        run_dir.mkdir(parents=True, exist_ok=True)
        prompt_file = run_dir / "prompt.txt"
        prompt_file.write_text(task.prompt, encoding="utf-8")
        return prompt_file

    @abstractmethod
    def run_task(self, task: EvalTask, repo_dir: Path, run_dir: Path) -> AgentRunResult:
        """Run an eval task in an isolated repository directory."""
