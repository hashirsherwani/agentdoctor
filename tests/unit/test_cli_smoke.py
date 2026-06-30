from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from agentdoctor.cli import app


def test_top_level_help_lists_final_commands() -> None:
    runner = CliRunner()

    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    for command in ("scan", "init", "risk", "eval", "optimize", "report", "task", "doctor"):
        assert command in result.stdout


def test_core_command_help_pages_render() -> None:
    runner = CliRunner()

    for command in ("risk", "eval", "optimize", "report"):
        result = runner.invoke(app, [command, "--help"])
        assert result.exit_code == 0
        assert "Usage:" in result.stdout


def test_scan_json_smoke(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "pyproject.toml").write_text("[project]\nname='sample'\n", encoding="utf-8")
    (tmp_path / "src/sample").mkdir(parents=True)
    (tmp_path / "src/sample/api.py").write_text("def hello():\n    return 'hi'\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    result = runner.invoke(app, ["scan", "--json"])

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert "readiness_score" in payload
    assert payload["languages"] == ["python"]
