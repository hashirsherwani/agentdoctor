from __future__ import annotations

from pathlib import Path

import yaml
from typer.testing import CliRunner

from agentdoctor.cli import app


def _write_task(path: Path, task_id: str = "metric_regression") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(
            {
                "id": task_id,
                "title": "Metric regression",
                "prompt": "Fix the metric regression.",
                "type": "bugfix",
                "difficulty": "easy",
                "visible_tests": ["pytest"],
                "success": {"risk_below": 80},
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )


def test_task_checkout_guidance_lists_uncommitted_patch_first(
    tmp_path: Path,
    monkeypatch,
) -> None:  # type: ignore[no-untyped-def]
    _write_task(tmp_path / ".agentdoctor/tasks/metric_regression.yml")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(app, ["task", "checkout", "metric_regression"])

    assert result.exit_code == 0
    uncommitted = "agentdoctor task grade metric_regression --diff HEAD"
    committed = "agentdoctor task grade metric_regression --diff HEAD~1..HEAD"
    assert "For uncommitted agent patches:" in result.stdout
    assert "For committed agent patches:" in result.stdout
    assert uncommitted in result.stdout
    assert committed in result.stdout
    assert result.stdout.index(uncommitted) < result.stdout.index(committed)
    assert (tmp_path / ".agentdoctor/manual/metric_regression/prompt.txt").exists()
