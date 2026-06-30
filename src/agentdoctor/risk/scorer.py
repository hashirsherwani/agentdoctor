"""Risk report assembly."""

from __future__ import annotations

from pathlib import Path

from agentdoctor.config import RiskConfig, load_config
from agentdoctor.diff.ast_python import analyze_python_changes
from agentdoctor.diff.ast_typescript import analyze_typescript_changes
from agentdoctor.diff.features import DiffFeatures, extract_features
from agentdoctor.diff.parser import parse_git_diff, read_patch_file
from agentdoctor.models import ChangedFile, RiskReport
from agentdoctor.risk.rules import collect_reasons, level_for_score


def _top_files(features: DiffFeatures, changed_files: list[ChangedFile]) -> list[str]:
    ordered: list[str] = []
    priority_groups = [
        features.auth_security_files,
        features.payment_billing_files,
        features.migration_schema_files,
        features.infra_files,
        features.public_api_files,
        features.generated_files,
    ]
    for group in priority_groups:
        for path in group:
            if path not in ordered:
                ordered.append(path)

    by_loc = sorted(changed_files, key=lambda file: file.additions + file.deletions, reverse=True)
    for file in by_loc:
        if file.path not in ordered:
            ordered.append(file.path)
        if len(ordered) >= 8:
            break
    return ordered[:8]


def _reviewer_focus(features: DiffFeatures, changed_files: list[ChangedFile]) -> list[str]:
    focus: list[str] = []
    risky = (
        features.auth_security_files
        + features.payment_billing_files
        + features.migration_schema_files
        + features.infra_files
    )
    if risky:
        focus.append(
            "Review domain-sensitive path changes for safety, permissions, and rollout risk."
        )
    if features.public_api_files:
        focus.append("Check public API compatibility and confirm tests or docs cover the change.")
    if features.generated_files:
        focus.append(
            "Confirm generated files were produced by the expected generator, not edited by hand."
        )
    if features.source_changed and not features.tests_changed:
        focus.append("Ask for regression tests or a clear reason tests were not changed.")
    if features.dependency_files or features.lockfiles:
        focus.append(
            "Review dependency and lockfile changes for necessity and supply-chain impact."
        )
    for path in _top_files(features, changed_files):
        focus.append(f"Inspect `{path}`.")
    return focus[:8]


def _suggested_actions(score: int) -> list[str]:
    level = level_for_score(score)
    if level == "low":
        return ["Proceed with normal review."]
    if level == "medium":
        return ["Use focused reviewer attention before merge."]
    if level == "high":
        return ["Require senior or domain review and passing tests before merge."]
    return ["Block until scope is reduced or explicit security/platform review signs off."]


def score_changed_files(
    changed_files: list[ChangedFile],
    risk_config: RiskConfig | None = None,
) -> RiskReport:
    """Score parsed changed files and return a complete report."""

    features = extract_features(changed_files, risk_config)
    python = analyze_python_changes(changed_files)
    typescript = analyze_typescript_changes(changed_files)
    reasons, signed_score = collect_reasons(features, python, typescript)
    score = max(0, min(100, signed_score))
    risky_paths = sorted(
        set(
            features.generated_files
            + features.public_api_files
            + features.auth_security_files
            + features.payment_billing_files
            + features.migration_schema_files
            + features.infra_files
        )
    )
    patch_bloat = float(features.loc_changed) / max(1, features.files_changed)
    return RiskReport(
        score=score,
        level=level_for_score(score),
        reasons=sorted(reasons, key=lambda reason: reason.points, reverse=True),
        changed_files=changed_files,
        patch_bloat_score=patch_bloat,
        risky_paths_touched=risky_paths,
        reviewer_focus=_reviewer_focus(features, changed_files),
        suggested_actions=_suggested_actions(score),
    )


def score_diff_range(
    diff_range: str,
    root: str | Path = ".",
    *,
    include_untracked: bool = False,
) -> RiskReport:
    config = load_config(Path(root) / "agentdoctor.yml")
    return score_changed_files(
        parse_git_diff(diff_range, root, include_untracked=include_untracked),
        config.risk,
    )


def score_patch_file(patch: str | Path, root: str | Path = ".") -> RiskReport:
    config = load_config(Path(root) / "agentdoctor.yml")
    return score_changed_files(read_patch_file(patch), config.risk)


def score_diff_range_with_config(
    diff_range: str,
    root: str | Path = ".",
    config_path: str | Path = "agentdoctor.yml",
    *,
    include_untracked: bool = False,
) -> RiskReport:
    config = load_config(Path(root) / config_path)
    return score_changed_files(
        parse_git_diff(diff_range, root, include_untracked=include_untracked),
        config.risk,
    )


def score_patch_file_with_config(
    patch: str | Path,
    root: str | Path = ".",
    config_path: str | Path = "agentdoctor.yml",
) -> RiskReport:
    config = load_config(Path(root) / config_path)
    return score_changed_files(read_patch_file(patch), config.risk)
