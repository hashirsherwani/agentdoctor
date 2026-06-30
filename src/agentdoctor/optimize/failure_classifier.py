"""Map eval and risk evidence into the optimizer failure taxonomy."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from agentdoctor.models import EvalResult, EvalRunSummary, RiskReport

FailureCounts = dict[str, int]

GRADER_FAILURE_MAP = {
    "manual_workflow_required": "test_not_run",
    "visible_tests_failed": "incomplete_fix",
    "hidden_tests_failed": "hidden_invariant_broken",
    "risk_too_high": "patch_bloat_high",
    "forbidden_file_touched": "forbidden_file_touched",
    "disallowed_file_touched": "wrong_module_edited",
    "expected_file_missing": "wrong_module_edited",
    "too_many_files_touched": "too_many_files_touched",
    "no_tests_added": "no_tests_added",
}

RISK_REASON_MAP = {
    "source-without-tests": "no_tests_added",
    "generated-file": "generated_file_edited",
    "public-api": "public_api_changed",
    "public-api-without-tests-docs": "public_api_changed",
    "ci-workflow": "security_sensitive_change",
    "dependency-manifest": "dependency_added_unnecessarily",
    "lockfile": "dependency_added_unnecessarily",
    "auth-security-path": "security_sensitive_change",
    "payment-billing-path": "security_sensitive_change",
    "migration-schema-path": "security_sensitive_change",
    "infra-deploy-path": "security_sensitive_change",
    "many-files": "too_many_files_touched",
    "several-files": "too_many_files_touched",
    "large-patch": "patch_bloat_high",
    "medium-patch": "patch_bloat_high",
    "snapshot-change": "overfit_to_visible_test",
    "python-public-function-signature": "public_api_changed",
    "python-public-class-signature": "public_api_changed",
    "python-broad-except": "security_sensitive_change",
    "python-eval-exec": "security_sensitive_change",
    "python-shell-true": "security_sensitive_change",
    "python-validation-removed": "incomplete_fix",
    "python-exception-handling-removed": "incomplete_fix",
    "ts-exported-symbol": "public_api_changed",
    "ts-any-introduced": "style_convention_ignored",
    "ts-public-index": "public_api_changed",
    "ts-validation-removed": "incomplete_fix",
    "ts-package-dependencies": "dependency_added_unnecessarily",
}


def classify_result(result: EvalResult) -> set[str]:
    """Return taxonomy labels for one eval result."""

    labels = {
        mapped
        for mode in result.failure_modes
        if (mapped := GRADER_FAILURE_MAP.get(mode)) is not None
    }
    if not result.visible_pass and not result.failure_modes:
        labels.add("test_not_run")
    if not result.hidden_pass and result.visible_pass:
        labels.add("hidden_invariant_broken")
    if result.files_touched > 8:
        labels.add("too_many_files_touched")
    if result.loc_changed > 500:
        labels.add("patch_bloat_high")
    if result.risk_score >= 60:
        labels.add("security_sensitive_change")
    return labels


def classify_risk_report(report: RiskReport) -> set[str]:
    """Return taxonomy labels from a saved risk report."""

    return {
        mapped
        for reason in report.reasons
        if (mapped := RISK_REASON_MAP.get(reason.code)) is not None
    }


def load_result_risk(result: EvalResult) -> RiskReport | None:
    """Load the risk report artifact for a result when available."""

    if not result.artifacts_dir:
        return None
    risk_path = Path(result.artifacts_dir) / "risk.json"
    if not risk_path.exists():
        return None
    try:
        return RiskReport.model_validate_json(risk_path.read_text(encoding="utf-8"))
    except ValueError:
        return None


def classify_failures(summary: EvalRunSummary) -> FailureCounts:
    """Aggregate optimizer failure taxonomy counts for an eval summary."""

    counter: Counter[str] = Counter()
    for result in summary.results:
        labels = classify_result(result)
        risk_report = load_result_risk(result)
        if risk_report is not None:
            labels.update(classify_risk_report(risk_report))
        for label in labels:
            counter[label] += 1
    return dict(sorted(counter.items(), key=lambda item: (-item[1], item[0])))
