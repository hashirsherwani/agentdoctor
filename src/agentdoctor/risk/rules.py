"""Transparent weighted risk rules."""

from __future__ import annotations

from collections.abc import Sequence

from agentdoctor.diff.ast_python import PythonSemanticFeatures
from agentdoctor.diff.ast_typescript import TypeScriptSemanticFeatures
from agentdoctor.diff.features import DiffFeatures
from agentdoctor.models import RiskLevel, RiskReason


def level_for_score(score: int) -> RiskLevel:
    if score >= 80:
        return RiskLevel.critical
    if score >= 60:
        return RiskLevel.high
    if score >= 30:
        return RiskLevel.medium
    return RiskLevel.low


def _reason(
    reasons: list[RiskReason],
    code: str,
    message: str,
    points: int,
    files: Sequence[str] = (),
) -> None:
    if points == 0:
        return
    reasons.append(RiskReason(code=code, message=message, points=max(points, 0), files=list(files)))


def collect_reasons(
    features: DiffFeatures,
    python: PythonSemanticFeatures,
    typescript: TypeScriptSemanticFeatures,
) -> tuple[list[RiskReason], int]:
    """Apply documented scoring rules and return reasons plus signed total."""

    reasons: list[RiskReason] = []
    total = 0

    def add(code: str, message: str, points: int, files: Sequence[str] = ()) -> None:
        nonlocal total
        total += points
        if points > 0:
            _reason(reasons, code, message, points, files)

    add(
        "source-without-tests",
        "Source files changed without test changes.",
        15 if features.source_changed and not features.tests_changed else 0,
        features.source_files,
    )
    add(
        "generated-file",
        "Generated files were edited.",
        25 if features.generated_files else 0,
        features.generated_files,
    )
    add(
        "public-api",
        "Public API files were touched.",
        18 if features.public_api_files else 0,
        features.public_api_files,
    )
    add(
        "public-api-without-tests-docs",
        "Public API changed without accompanying tests or docs.",
        25
        if features.public_api_files and not features.tests_changed and not features.docs_changed
        else 0,
        features.public_api_files,
    )
    add(
        "ci-workflow",
        "CI workflow files changed.",
        15 if features.ci_files else 0,
        features.ci_files,
    )
    add(
        "dependency-manifest",
        "Dependency manifest changed.",
        15 if features.dependency_files else 0,
        features.dependency_files,
    )
    add("lockfile", "Lockfile changed.", 10 if features.lockfiles else 0, features.lockfiles)
    add(
        "auth-security-path",
        "Auth or security-sensitive paths changed.",
        25 if features.auth_security_files else 0,
        features.auth_security_files,
    )
    add(
        "payment-billing-path",
        "Payment or billing paths changed.",
        25 if features.payment_billing_files else 0,
        features.payment_billing_files,
    )
    add(
        "migration-schema-path",
        "Migration or schema paths changed.",
        20 if features.migration_schema_files else 0,
        features.migration_schema_files,
    )
    add(
        "infra-deploy-path",
        "Infrastructure or deployment paths changed.",
        15 if features.infra_files else 0,
        features.infra_files,
    )
    add(
        "file-deletion",
        "Files were deleted.",
        10 if features.deleted_files else 0,
        features.deleted_files,
    )
    add(
        "binary-file",
        "Binary files changed.",
        10 if features.binary_files else 0,
        features.binary_files,
    )
    add("many-files", "More than 20 files changed.", 20 if features.files_changed > 20 else 0)
    add(
        "several-files",
        "More than 8 files changed.",
        10 if 8 < features.files_changed <= 20 else 0,
    )
    add("large-patch", "More than 1500 changed lines.", 20 if features.loc_changed > 1500 else 0)
    add(
        "medium-patch",
        "More than 500 changed lines.",
        10 if 500 < features.loc_changed <= 1500 else 0,
    )
    add(
        "snapshot-change",
        "Snapshot files changed.",
        10 if features.snapshot_files and features.source_changed else 0,
        features.snapshot_files,
    )

    add(
        "tests-updated",
        "Relevant tests were added or updated.",
        -10 if features.source_changed and features.tests_changed else 0,
        features.test_files,
    )
    add(
        "docs-updated",
        "Docs were updated with public API changes.",
        -8 if features.public_api_files and features.docs_changed else 0,
        features.docs_files,
    )
    add(
        "test-only",
        "Patch changes tests only.",
        -15 if features.only_tests_changed else 0,
        features.test_files,
    )
    add(
        "docs-only",
        "Patch changes docs only.",
        -20 if features.only_docs_changed else 0,
        features.docs_files,
    )

    add(
        "python-public-function-signature",
        "Python public function signatures changed.",
        18 if python.public_function_signature_files else 0,
        python.public_function_signature_files,
    )
    add(
        "python-public-class-signature",
        "Python public class signatures changed.",
        18 if python.public_class_signature_files else 0,
        python.public_class_signature_files,
    )
    add(
        "python-broad-except",
        "Broad Python except introduced.",
        10 if python.broad_except_files else 0,
        python.broad_except_files,
    )
    add(
        "python-eval-exec",
        "Python eval or exec introduced.",
        30 if python.eval_exec_files else 0,
        python.eval_exec_files,
    )
    add(
        "python-shell-true",
        "Python subprocess shell=True introduced.",
        25 if python.shell_true_files else 0,
        python.shell_true_files,
    )
    add(
        "python-validation-removed",
        "Python validation-like branch removed.",
        15 if python.validation_removed_files else 0,
        python.validation_removed_files,
    )
    add(
        "python-exception-handling-removed",
        "Python exception handling removed.",
        10 if python.exception_handling_removed_files else 0,
        python.exception_handling_removed_files,
    )

    add(
        "ts-exported-symbol",
        "TypeScript exported symbol changed.",
        18 if typescript.exported_symbol_files else 0,
        typescript.exported_symbol_files,
    )
    add(
        "ts-any-introduced",
        "TypeScript any introduced.",
        8 if typescript.any_introduced_files else 0,
        typescript.any_introduced_files,
    )
    add(
        "ts-public-index",
        "TypeScript public index export changed.",
        18 if typescript.public_index_files else 0,
        typescript.public_index_files,
    )
    add(
        "ts-validation-removed",
        "TypeScript validation-like branch removed.",
        15 if typescript.validation_removed_files else 0,
        typescript.validation_removed_files,
    )
    add(
        "ts-package-dependencies",
        "TypeScript package dependencies changed.",
        15 if typescript.package_dependency_files else 0,
        typescript.package_dependency_files,
    )

    return reasons, total
