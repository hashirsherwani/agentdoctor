from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from agentdoctor.models import (
    ChangedFile,
    ChangeStatus,
    CommandSet,
    EvalRunSummary,
    EvalTask,
    Finding,
    RepoScanResult,
    RiskLevel,
    RiskReason,
    RiskReport,
    SuccessCriteria,
)


def test_repo_scan_result_serializes_to_json() -> None:
    result = RepoScanResult(
        root=".",
        languages=["python"],
        package_managers=["pip"],
        commands=CommandSet(test=["pytest"], lint=["ruff check ."], typecheck=["mypy src"]),
        readiness_score=72,
        findings=[Finding(code="missing-ci", message="No CI workflow found", severity="warning")],
    )

    payload = json.loads(result.model_dump_json())

    assert payload["root"] == "."
    assert payload["commands"]["test"] == ["pytest"]
    assert payload["readiness_score"] == 72
    assert payload["findings"][0]["severity"] == "warning"


def test_changed_file_requires_old_path_for_rename() -> None:
    with pytest.raises(ValidationError, match="renamed files require old_path"):
        ChangedFile(path="new.py", status=ChangeStatus.renamed)


def test_risk_report_bounds_score() -> None:
    report = RiskReport(
        score=40,
        level=RiskLevel.medium,
        reasons=[
            RiskReason(
                code="source-no-tests",
                message="Source changed without tests",
                points=20,
            )
        ],
        changed_files=[ChangedFile(path="src/package/api.py", additions=4)],
        reviewer_focus=["Check behavior and tests"],
        suggested_actions=["Add regression tests"],
    )

    assert json.loads(report.model_dump_json())["level"] == "medium"

    with pytest.raises(ValidationError):
        RiskReport(score=101, level=RiskLevel.critical)


def test_eval_task_validates_schema_shape() -> None:
    task = EvalTask(
        id="timezone_invoice_bug",
        title="Fix invoice timezone bug",
        prompt="Fix the bug and add tests.",
        type="bugfix",
        difficulty="medium",
        split="train",
        visible_tests=["pytest tests/invoices/test_timezone.py"],
        hidden_tests=["pytest .agentdoctor/hidden/test_invoice_backcompat.py"],
        expected_files=["src/invoices/timezone.py"],
        forbidden_files=["migrations/**"],
        success=SuccessCriteria(risk_below=60),
    )

    payload = task.model_dump(mode="json")

    assert payload["type"] == "bugfix"
    assert payload["success"]["risk_below"] == 60


def test_eval_run_summary_rejects_impossible_counts() -> None:
    with pytest.raises(ValidationError, match="tasks_passed cannot exceed tasks_total"):
        EvalRunSummary(
            run_id="run-1",
            agent="manual",
            tasks_total=1,
            tasks_passed=2,
            visible_pass_rate=1,
            hidden_pass_rate=1,
            average_risk_score=0,
        )
