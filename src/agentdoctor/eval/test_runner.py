"""Visible and hidden eval test command execution."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CommandRun:
    command: str
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "stdout", self.stdout or "")
        object.__setattr__(self, "stderr", self.stderr or "")

    @property
    def passed(self) -> bool:
        return self.returncode == 0 and not self.timed_out


@dataclass(frozen=True)
class TestRunResult:
    runs: list[CommandRun]

    @property
    def passed(self) -> bool:
        return all(run.passed for run in self.runs)

    def to_log(self) -> str:
        lines: list[str] = []
        for run in self.runs:
            lines.append(f"$ {run.command}")
            lines.append(f"exit_code={run.returncode}")
            if run.timed_out:
                lines.append("timed_out=true")
            if run.stdout:
                lines.append("\n[stdout]\n" + run.stdout.rstrip())
            if run.stderr:
                lines.append("\n[stderr]\n" + run.stderr.rstrip())
            lines.append("")
        return "\n".join(lines)


def _text(value: bytes | str | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def run_commands(
    commands: list[str],
    repo_dir: str | Path,
    *,
    timeout_seconds: int,
) -> TestRunResult:
    """Run trusted repo-owner test commands and capture output."""

    runs: list[CommandRun] = []
    for command in commands:
        try:
            completed = subprocess.run(
                command,
                cwd=Path(repo_dir),
                shell=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                timeout=timeout_seconds,
                check=False,
            )
            runs.append(
                CommandRun(
                    command=command,
                    returncode=completed.returncode,
                    stdout=completed.stdout or "",
                    stderr=completed.stderr or "",
                )
            )
        except subprocess.TimeoutExpired as exc:
            runs.append(
                CommandRun(
                    command=command,
                    returncode=124,
                    stdout=_text(exc.stdout),
                    stderr=_text(exc.stderr) or f"Command timed out after {timeout_seconds}s",
                    timed_out=True,
                )
            )
    return TestRunResult(runs=runs)
