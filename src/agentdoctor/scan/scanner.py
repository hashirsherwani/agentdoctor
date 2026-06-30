"""High-level repository scanner."""

from __future__ import annotations

from pathlib import Path

from agentdoctor.models import RepoScanResult
from agentdoctor.scan.ci_detect import detect_ci_files
from agentdoctor.scan.files import iter_repo_files, to_repo_path
from agentdoctor.scan.language_detect import (
    detect_frameworks,
    detect_languages,
    detect_package_managers,
)
from agentdoctor.scan.readiness_score import score_readiness
from agentdoctor.scan.risk_paths import (
    detect_dangerous_paths,
    detect_generated_paths,
    detect_instruction_files,
    detect_public_api_paths,
)
from agentdoctor.scan.test_detect import detect_commands


def scan_repository(root: str | Path = ".") -> RepoScanResult:
    repo_root = Path(root).resolve()
    files = iter_repo_files(repo_root)
    languages = detect_languages(repo_root, files)
    commands = detect_commands(repo_root, languages)
    ci_files = detect_ci_files(repo_root)
    generated_paths = detect_generated_paths(repo_root, files)
    public_api_paths = detect_public_api_paths(repo_root, files)
    dangerous_paths = detect_dangerous_paths(repo_root, files)
    instruction_files = detect_instruction_files(repo_root, files)
    has_tasks = any(
        to_repo_path(repo_root, path).startswith(".agentdoctor/tasks/") for path in files
    )
    score, findings, recommendations = score_readiness(
        instruction_files=instruction_files,
        commands=commands,
        ci_files=ci_files,
        languages=languages,
        generated_paths=generated_paths,
        public_api_paths=public_api_paths,
        dangerous_paths=dangerous_paths,
        has_agentdoctor_tasks=has_tasks,
    )
    return RepoScanResult(
        root=str(repo_root),
        languages=languages,
        frameworks=detect_frameworks(repo_root),
        package_managers=detect_package_managers(repo_root),
        commands=commands,
        ci_files=ci_files,
        generated_paths=generated_paths,
        public_api_paths=public_api_paths,
        dangerous_paths=dangerous_paths,
        existing_instruction_files=instruction_files,
        readiness_score=score,
        findings=findings,
        recommendations=recommendations,
    )
