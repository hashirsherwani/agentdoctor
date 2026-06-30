"""Eval result grading."""

from __future__ import annotations

from fnmatch import fnmatch
from pathlib import Path

from agentdoctor.diff.parser import parse_patch_text
from agentdoctor.eval.test_runner import TestRunResult
from agentdoctor.models import EvalResult, EvalTask, RiskReport


def _matches(path: str, patterns: list[str]) -> bool:
    normalized = path.replace("\\", "/")
    return any(fnmatch(normalized, pattern) for pattern in patterns)


def grade_task(
    task: EvalTask,
    *,
    agent: str,
    visible: TestRunResult,
    hidden: TestRunResult,
    risk_report: RiskReport,
    patch_text: str,
    artifacts_dir: Path | None = None,
) -> EvalResult:
    """Combine tests, risk, and file constraints into a task result."""

    changed_files = [file.path.replace("\\", "/") for file in parse_patch_text(patch_text)]
    forbidden_touched = [path for path in changed_files if _matches(path, task.forbidden_files)]
    allowed_violations = []
    if task.allowed_files:
        allowed_violations = [
            path for path in changed_files if not _matches(path, task.allowed_files)
        ]
    missing_expected = [
        pattern for pattern in task.expected_files if not _matches_any_file(changed_files, pattern)
    ]
    tests_added = any(
        "/test" in f"/{path}" or Path(path).name.startswith("test_") for path in changed_files
    )
    failure_modes: list[str] = []
    if task.success.visible_tests_pass and not visible.passed:
        failure_modes.append("visible_tests_failed")
    if task.success.hidden_tests_pass and not hidden.passed:
        failure_modes.append("hidden_tests_failed")
    risk_limit = min(task.success.risk_below, task.risk_expectations.max_risk_score)
    if risk_report.score > risk_limit:
        failure_modes.append("risk_too_high")
    if task.success.forbidden_files_untouched and forbidden_touched:
        failure_modes.append("forbidden_file_touched")
    if allowed_violations:
        failure_modes.append("disallowed_file_touched")
    if task.success.expected_files_touched and missing_expected:
        failure_modes.append("expected_file_missing")
    if (
        task.risk_expectations.max_files_touched is not None
        and len(changed_files) > task.risk_expectations.max_files_touched
    ):
        failure_modes.append("too_many_files_touched")
    if task.risk_expectations.require_tests and risk_report.changed_files and not tests_added:
        failure_modes.append("no_tests_added")

    return EvalResult(
        task_id=task.id,
        agent=agent,
        visible_pass=visible.passed,
        hidden_pass=hidden.passed,
        risk_score=risk_report.score,
        risk_level=risk_report.level,
        files_touched=len(changed_files),
        loc_changed=sum(file.additions + file.deletions for file in risk_report.changed_files),
        forbidden_files_touched=forbidden_touched,
        tests_added=tests_added,
        success=not failure_modes,
        failure_modes=failure_modes,
        artifacts_dir=str(artifacts_dir) if artifacts_dir else None,
    )


def _matches_any_file(paths: list[str], pattern: str) -> bool:
    return any(fnmatch(path, pattern) for path in paths)
