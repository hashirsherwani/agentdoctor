from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from agentdoctor.agents import AgentRunResult, CodexAdapter, CommandAdapter, ManualAdapter
from agentdoctor.models import Difficulty, EvalTask, SuccessCriteria, TaskType


def _task() -> EvalTask:
    return EvalTask(
        id="adapter_task",
        title="Adapter task",
        prompt="Write the marker file.",
        type=TaskType.bugfix,
        difficulty=Difficulty.easy,
        visible_tests=[f'"{sys.executable}" -c "print(1)"'],
        success=SuccessCriteria(),
    )


def test_agent_run_result_serializes_ok_state() -> None:
    result = AgentRunResult(stdout="out", stderr="", returncode=0, command="agent run")

    assert result.ok is True
    assert result.to_dict() == {
        "stdout": "out",
        "stderr": "",
        "returncode": 0,
        "unavailable": False,
        "ok": True,
        "command": "agent run",
    }


def test_agent_run_result_coerces_none_output_to_strings() -> None:
    result = AgentRunResult(stdout=None, stderr=None, returncode=0)  # type: ignore[arg-type]

    assert result.stdout == ""
    assert result.stderr == ""
    assert result.to_dict()["stdout"] == ""
    assert result.to_dict()["stderr"] == ""


def test_command_adapter_expands_placeholders_and_writes_prompt(tmp_path: Path) -> None:
    repo_dir = tmp_path / "repo"
    run_dir = tmp_path / "run"
    repo_dir.mkdir()
    task = _task()
    adapter = CommandAdapter(
        f'"{sys.executable}" -c "import os, pathlib; '
        "pathlib.Path(os.environ['AGENTDOCTOR_REPO_DIR'], 'marker.txt').write_text("
        "pathlib.Path(os.environ['AGENTDOCTOR_PROMPT_FILE']).read_text())\""
    )

    result = adapter.run_task(task, repo_dir, run_dir)

    assert result.ok is True
    assert result.command is not None
    assert (run_dir / "prompt.txt").read_text(encoding="utf-8") == task.prompt
    assert (repo_dir / "marker.txt").read_text(encoding="utf-8") == task.prompt


def test_command_adapter_forces_utf8_and_preserves_unicode_output(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls: list[dict[str, Any]] = []
    unicode_stdout = "metric μ and “smart quotes”"
    unicode_stderr = "done ✅"

    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append({"args": args, "kwargs": kwargs})
        return subprocess.CompletedProcess(
            args=args[0],
            returncode=0,
            stdout=unicode_stdout,
            stderr=unicode_stderr,
        )

    monkeypatch.setattr("agentdoctor.agents.command.subprocess.run", fake_run)
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    result = CommandAdapter("agent run", timeout_seconds=7).run_task(
        _task(),
        repo_dir,
        tmp_path / "run",
    )

    assert result.stdout == unicode_stdout
    assert result.stderr == unicode_stderr
    assert calls[0]["kwargs"]["encoding"] == "utf-8"
    assert calls[0]["kwargs"]["errors"] == "replace"
    assert calls[0]["kwargs"]["text"] is True
    assert calls[0]["kwargs"]["timeout"] == 7


def test_command_adapter_coerces_none_completed_output(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args=args[0], returncode=0, stdout=None, stderr=None)

    monkeypatch.setattr("agentdoctor.agents.command.subprocess.run", fake_run)
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    result = CommandAdapter("agent run").run_task(_task(), repo_dir, tmp_path / "run")

    assert result.stdout == ""
    assert result.stderr == ""


def test_command_adapter_reports_bad_placeholder(tmp_path: Path) -> None:
    adapter = CommandAdapter("agent {missing}")

    with pytest.raises(ValueError, match="Unsupported agent command placeholder"):
        adapter.build_command(_task(), tmp_path, tmp_path / "run", tmp_path / "run" / "prompt.txt")


def test_manual_adapter_returns_workflow_message(tmp_path: Path) -> None:
    result = ManualAdapter().run_task(_task(), tmp_path, tmp_path / "run")

    assert result.unavailable is True
    assert result.returncode == 2
    assert "Manual eval mode" in result.stdout
    assert (tmp_path / "run" / "prompt.txt").exists()


def test_codex_adapter_unavailable_when_default_binary_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("agentdoctor.agents.codex.shutil.which", lambda name: None)

    available, reason = CodexAdapter().available()

    assert available is False
    assert reason is not None
    assert "Codex CLI not found" in reason


def test_codex_adapter_override_does_not_require_codex_binary(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr("agentdoctor.agents.codex.shutil.which", lambda name: None)
    adapter = CodexAdapter(f'"{sys.executable}" -c "print({{task_id}})"')

    available, reason = adapter.available()
    command = adapter.build_command(_task(), tmp_path, tmp_path / "run", tmp_path / "prompt.txt")

    assert available is True
    assert reason is None
    assert "adapter_task" in command


def test_codex_adapter_default_uses_exec_prompt_text(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append({"args": args, "kwargs": kwargs})
        return subprocess.CompletedProcess(
            args=args[0],
            returncode=0,
            stdout="μ “ok” ✅",
            stderr="",
        )

    monkeypatch.setattr("agentdoctor.agents.codex.subprocess.run", fake_run)
    repo_dir = tmp_path / "repo"
    run_dir = tmp_path / "run"
    repo_dir.mkdir()

    result = CodexAdapter(timeout_seconds=12).run_task(_task(), repo_dir, run_dir)

    assert result.ok is True
    assert calls
    argv = calls[0]["args"][0]
    assert argv == ["codex", "exec", _task().prompt]
    assert "--prompt-file" not in argv
    assert calls[0]["kwargs"]["cwd"] == repo_dir
    assert calls[0]["kwargs"]["capture_output"] is True
    assert calls[0]["kwargs"]["encoding"] == "utf-8"
    assert calls[0]["kwargs"]["errors"] == "replace"
    assert calls[0]["kwargs"]["text"] is True
    assert calls[0]["kwargs"]["timeout"] == 12
    assert result.stdout == "μ “ok” ✅"
    assert (run_dir / "prompt.txt").read_text(encoding="utf-8") == _task().prompt
    assert result.command is not None
    assert result.command.startswith("codex exec ")
    assert "--prompt-file" not in result.command


def test_codex_adapter_default_coerces_none_completed_output(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args=args[0], returncode=0, stdout=None, stderr=None)

    monkeypatch.setattr("agentdoctor.agents.codex.subprocess.run", fake_run)
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    result = CodexAdapter().run_task(_task(), repo_dir, tmp_path / "run")

    assert result.stdout == ""
    assert result.stderr == ""


def test_codex_adapter_default_build_command_uses_exec_not_prompt_file(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    prompt_file = run_dir / "prompt.txt"
    prompt_file.write_text("Fix the issue", encoding="utf-8")

    command = CodexAdapter().build_command(_task(), tmp_path, run_dir, prompt_file)

    assert command == "codex exec 'Fix the issue'"
    assert "--prompt-file" not in command
