"""Readiness scoring for AI-agent-friendly repositories."""

from __future__ import annotations

from agentdoctor.models import CommandSet, Finding, Severity


def score_readiness(
    *,
    instruction_files: list[str],
    commands: CommandSet,
    ci_files: list[str],
    languages: list[str],
    generated_paths: list[str],
    public_api_paths: list[str],
    dangerous_paths: list[str],
    has_agentdoctor_tasks: bool,
) -> tuple[int, list[Finding], list[str]]:
    findings: list[Finding] = []
    recommendations: list[str] = []
    score = 0

    if instruction_files:
        score += 20
    else:
        findings.append(
            Finding(
                code="missing-agent-instructions",
                message="No agent instruction files were found.",
                severity=Severity.warning,
                recommendation="Run agentdoctor init --all to generate repo-specific guidance.",
            )
        )
        recommendations.append("Add AGENTS.md, CLAUDE.md, or Copilot repository instructions.")

    test_points = 0
    if commands.test:
        test_points += 10
    if commands.lint:
        test_points += 5
    if commands.typecheck:
        test_points += 5
    score += test_points
    if not commands.test:
        findings.append(
            Finding(
                code="missing-test-command",
                message="No test command was detected.",
                severity=Severity.warning,
                recommendation="Document the main test command in agentdoctor.yml or README.md.",
            )
        )
        recommendations.append("Document a deterministic test command.")

    if ci_files:
        score += 15
    else:
        findings.append(
            Finding(
                code="missing-ci",
                message="No GitHub Actions workflow was detected.",
                severity=Severity.info,
                recommendation="Add CI or document equivalent local verification.",
            )
        )

    structure_points = 0
    if languages:
        structure_points += 8
    if commands.install:
        structure_points += 4
    if any(path in languages for path in ("python", "typescript", "javascript")):
        structure_points += 3
    score += structure_points

    if generated_paths or dangerous_paths:
        score += 10
    else:
        findings.append(
            Finding(
                code="undocumented-generated-risk-policy",
                message="No generated or risky paths were detected.",
                severity=Severity.info,
                recommendation="Confirm generated and high-risk paths in instructions.",
            )
        )

    if public_api_paths:
        score += 10
    else:
        recommendations.append("Identify public API entry points in AGENTS.md or agentdoctor.yml.")

    if has_agentdoctor_tasks:
        score += 10
    else:
        findings.append(
            Finding(
                code="missing-eval-tasks",
                message="No .agentdoctor/tasks eval tasks were found.",
                severity=Severity.info,
                recommendation="Create at least one eval task to measure agent reliability.",
            )
        )

    return min(score, 100), findings, recommendations
