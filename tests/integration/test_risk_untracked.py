from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agentdoctor.cli import UNTRACKED_DIFF_WARNING, app


def _run_git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )


def _init_repo(repo: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git executable not available")
    _run_git(repo, "init")
    _run_git(repo, "config", "user.email", "agentdoctor@example.test")
    _run_git(repo, "config", "user.name", "AgentDoctor Test")
    (repo / "README.md").write_text("# Fixture\n", encoding="utf-8")
    _run_git(repo, "add", "README.md")
    _run_git(repo, "commit", "-m", "initial")


def test_risk_warns_for_untracked_docs_file(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _init_repo(tmp_path)
    docs_file = tmp_path / "docs" / "new.md"
    docs_file.parent.mkdir()
    docs_file.write_text("# New docs\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(app, ["risk", "--diff", "HEAD", "--format", "markdown"])

    assert result.exit_code == 0
    assert UNTRACKED_DIFF_WARNING in result.stderr
    assert "Files changed: **0**" in result.stdout


def test_risk_include_untracked_docs_file_is_low_risk(
    tmp_path: Path,
    monkeypatch,
) -> None:  # type: ignore[no-untyped-def]
    _init_repo(tmp_path)
    docs_file = tmp_path / "docs" / "new.md"
    docs_file.parent.mkdir()
    docs_file.write_text("# New docs\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(
        app,
        ["risk", "--diff", "HEAD", "--include-untracked", "--format", "json"],
    )

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["score"] == 0
    assert payload["level"] == "low"
    assert payload["changed_files"][0]["path"] == "docs/new.md"
    assert payload["changed_files"][0]["status"] == "added"


def test_risk_include_untracked_source_file_scores_source_without_tests(
    tmp_path: Path,
    monkeypatch,
) -> None:  # type: ignore[no-untyped-def]
    _init_repo(tmp_path)
    source_file = tmp_path / "src" / "pkg" / "feature.py"
    source_file.parent.mkdir(parents=True)
    source_file.write_text("def feature() -> int:\n    return 1\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(
        app,
        ["risk", "--diff", "HEAD", "--include-untracked", "--format", "json"],
    )

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    reason_codes = {reason["code"] for reason in payload["reasons"]}
    assert payload["score"] >= 15
    assert payload["changed_files"][0]["path"] == "src/pkg/feature.py"
    assert "source-without-tests" in reason_codes
