from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from agentdoctor.cli import _git_diff_text
from agentdoctor.diff import parser
from agentdoctor.eval import runner, worktree
from agentdoctor.eval.test_runner import CommandRun, run_commands

UNICODE_TEXT = "metric \u03bc and \u201csmart quotes\u201d \U0001f600"


def _completed(
    args: object,
    *,
    returncode: int = 0,
    stdout: str | None = UNICODE_TEXT,
    stderr: str | None = "",
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        args=args,
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
    )


def _assert_utf8_replace(kwargs: dict[str, Any]) -> None:
    assert kwargs["text"] is True
    assert kwargs["encoding"] == "utf-8"
    assert kwargs["errors"] == "replace"
    assert kwargs["capture_output"] is True


def test_run_commands_forces_utf8_replace_and_preserves_unicode(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(kwargs)
        return _completed(args[0])

    monkeypatch.setattr("agentdoctor.eval.test_runner.subprocess.run", fake_run)

    result = run_commands(["pytest"], tmp_path, timeout_seconds=5)

    _assert_utf8_replace(calls[0])
    assert result.runs[0].stdout == UNICODE_TEXT


def test_run_commands_timeout_decodes_invalid_bytes_with_replacement(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(
            cmd=args[0],
            timeout=5,
            output=b"\x81\xce\xbc",
            stderr=b"\x81",
        )

    monkeypatch.setattr("agentdoctor.eval.test_runner.subprocess.run", fake_run)

    result = run_commands(["pytest"], tmp_path, timeout_seconds=5)

    assert result.runs[0].stdout == "\ufffd\u03bc"
    assert result.runs[0].stderr == "\ufffd"


def test_command_run_coerces_none_output_to_strings() -> None:
    run = CommandRun(command="pytest", returncode=0, stdout=None, stderr=None)  # type: ignore[arg-type]

    assert run.stdout == ""
    assert run.stderr == ""


def test_diff_parser_git_helpers_force_utf8_replace(monkeypatch: Any, tmp_path: Path) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(kwargs)
        if args[0][1] == "status":
            return _completed(args[0], stdout="?? docs/\u03bc.md\0")
        return _completed(args[0], stdout="")

    monkeypatch.setattr("agentdoctor.diff.parser.subprocess.run", fake_run)

    assert parser.list_untracked_files(tmp_path) == ["docs/\u03bc.md"]
    assert parser.parse_git_diff("HEAD", tmp_path) == []
    assert len(calls) == 2
    for kwargs in calls:
        _assert_utf8_replace(kwargs)


def test_eval_runner_git_helpers_force_utf8_replace(monkeypatch: Any, tmp_path: Path) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(kwargs)
        if args[0][1] == "status":
            return _completed(args[0], stdout=" M src/\u03bc.py\n")
        return _completed(args[0], stdout=UNICODE_TEXT)

    monkeypatch.setattr("agentdoctor.eval.runner.subprocess.run", fake_run)

    assert runner._git_diff(tmp_path) == UNICODE_TEXT
    assert runner._changed_files(tmp_path, "") == ["src/\u03bc.py"]
    assert len(calls) == 2
    for kwargs in calls:
        _assert_utf8_replace(kwargs)


def test_worktree_creation_forces_utf8_replace(monkeypatch: Any, tmp_path: Path) -> None:
    calls: list[dict[str, Any]] = []
    source = tmp_path / "source"
    run_dir = tmp_path / "run"
    source.mkdir()
    (source / "README.md").write_text(UNICODE_TEXT, encoding="utf-8")

    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(kwargs)
        return _completed(args[0], returncode=1, stdout="", stderr=UNICODE_TEXT)

    monkeypatch.setattr("agentdoctor.eval.worktree.subprocess.run", fake_run)

    workspace = worktree.create_workspace(source, run_dir)

    _assert_utf8_replace(calls[0])
    assert workspace.used_git_worktree is False
    assert (workspace.repo_dir / "README.md").read_text(encoding="utf-8") == UNICODE_TEXT


def test_cli_git_diff_text_forces_utf8_replace(monkeypatch: Any, tmp_path: Path) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(kwargs)
        return _completed(args[0], stdout=UNICODE_TEXT)

    monkeypatch.setattr("agentdoctor.cli.subprocess.run", fake_run)

    assert _git_diff_text("HEAD", tmp_path) == UNICODE_TEXT
    _assert_utf8_replace(calls[0])
