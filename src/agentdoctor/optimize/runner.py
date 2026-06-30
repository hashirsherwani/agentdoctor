"""Top-level optimizer orchestration and reports."""

from __future__ import annotations

import json
from pathlib import Path

from agentdoctor.config import load_config
from agentdoctor.eval.runner import run_eval
from agentdoctor.models import EvalRunSummary, OptimizationReport
from agentdoctor.optimize.candidate_generator import (
    InstructionCandidate,
    format_candidate_section,
    generate_candidates,
)
from agentdoctor.optimize.evaluator import evaluate_candidate
from agentdoctor.optimize.failure_classifier import classify_failures
from agentdoctor.optimize.selector import CandidateDecision, select_candidate


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _candidate_markdown(candidate: InstructionCandidate) -> str:
    modes = ", ".join(candidate.failure_modes)
    return (
        f"# {candidate.title}\n\n"
        f"- ID: `{candidate.id}`\n"
        f"- Failure modes: {modes}\n\n"
        "## Instruction Snippet\n\n"
        f"{candidate.instruction.strip()}\n"
    )


def _apply_accepted(target: Path, candidate: InstructionCandidate, max_bytes: int) -> None:
    existing = target.read_text(encoding="utf-8") if target.exists() else ""
    content = existing.rstrip() + format_candidate_section(candidate)
    encoded_size = len(content.encode("utf-8"))
    if encoded_size > max_bytes:
        msg = (
            f"Accepted candidate would make {target.as_posix()} {encoded_size} bytes, "
            f"above configured limit {max_bytes}."
        )
        raise ValueError(msg)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def _decision_line(decision: CandidateDecision) -> str:
    status = "accepted" if decision.accepted else "rejected"
    return f"{decision.candidate.id}: {status} - {decision.reason}"


def optimize_instructions(
    *,
    root: str | Path,
    tasks_path: str | Path,
    agent: str = "manual",
    agent_command: str | None = None,
    target: str | Path = "AGENTS.md",
    output: str | Path = ".agentdoctor/optimization/latest",
    apply: bool = False,
    split: str = "train",
    expose_hidden_tests: bool = False,
) -> OptimizationReport:
    """Run baseline eval, generate candidates, evaluate, select, and report."""

    repo_root = Path(root).resolve()
    output_dir = Path(output)
    output_dir.mkdir(parents=True, exist_ok=True)
    config = load_config(repo_root / "agentdoctor.yml")
    target_path = Path(target)
    candidate_split = split

    baseline = run_eval(
        root=repo_root,
        tasks_path=tasks_path,
        agent=agent,
        agent_command=agent_command,
        split=candidate_split,
        output=output_dir / "baseline",
        expose_hidden_tests=expose_hidden_tests,
    )
    failure_taxonomy = classify_failures(baseline)
    candidates = generate_candidates(
        failure_taxonomy,
        eval_summary=baseline,
        tasks_path=tasks_path,
    )
    candidates_dir = output_dir / "candidates"
    candidates_dir.mkdir(parents=True, exist_ok=True)
    for candidate in candidates:
        (candidates_dir / f"{candidate.id}.md").write_text(
            _candidate_markdown(candidate),
            encoding="utf-8",
        )

    decisions: list[CandidateDecision] = []
    accepted_decision: CandidateDecision | None = None
    for candidate in candidates:
        try:
            train_summary = evaluate_candidate(
                root=repo_root,
                tasks_path=tasks_path,
                agent=agent,
                agent_command=agent_command,
                target=target_path,
                candidate=candidate,
                output_dir=candidates_dir / candidate.id,
                config=config,
                split=candidate_split,
                expose_hidden_tests=expose_hidden_tests,
            )
            decision = select_candidate(
                candidate=candidate,
                baseline=baseline,
                train_summary=train_summary,
                config=config.optimizer,
            )
        except (RuntimeError, ValueError) as exc:
            empty = EvalRunSummary(
                run_id=f"{candidate.id}-failed",
                agent=agent,
                tasks_total=0,
                tasks_passed=0,
                visible_pass_rate=0,
                hidden_pass_rate=0,
                average_risk_score=0,
            )
            decision = CandidateDecision(
                candidate=candidate,
                accepted=False,
                reason=str(exc),
                train_summary=empty,
            )
        decisions.append(decision)
        if decision.accepted and accepted_decision is None:
            accepted_decision = decision

    accepted_changes = [
        _decision_line(decision) for decision in decisions if decision.accepted
    ]
    rejected_changes = [
        _decision_line(decision) for decision in decisions if not decision.accepted
    ]
    applied = False
    if apply and accepted_decision is not None:
        _apply_accepted(
            repo_root / target_path,
            accepted_decision.candidate,
            config.optimizer.max_instruction_bytes,
        )
        applied = True

    report = OptimizationReport(
        target_file=target_path.as_posix(),
        baseline=baseline,
        candidate=accepted_decision.train_summary if accepted_decision else None,
        accepted_changes=accepted_changes,
        rejected_changes=rejected_changes,
        failure_taxonomy=failure_taxonomy,
        report_dir=str(output_dir),
        applied=applied,
    )
    _write_json(output_dir / "report.json", report.model_dump(mode="json"))
    (output_dir / "report.md").write_text(
        render_optimization_markdown(report),
        encoding="utf-8",
    )
    return report


def render_optimization_markdown(report: OptimizationReport) -> str:
    """Render a compact before/after optimizer report."""

    lines = [
        "# AgentDoctor Optimization Report",
        "",
        f"- Target: `{report.target_file}`",
        f"- Applied: **{report.applied}**",
        "",
        "## Baseline",
        "",
        f"- Tasks passed: **{report.baseline.tasks_passed}/{report.baseline.tasks_total}**",
        f"- Visible pass rate: **{report.baseline.visible_pass_rate:.0%}**",
        f"- Hidden pass rate: **{report.baseline.hidden_pass_rate:.0%}**",
        f"- Average risk score: **{report.baseline.average_risk_score:.1f}**",
        "",
        "## Failure Taxonomy",
        "",
    ]
    if report.failure_taxonomy:
        lines.extend(
            f"- `{mode}`: {count}" for mode, count in sorted(report.failure_taxonomy.items())
        )
    else:
        lines.append("- No optimizer failure modes detected.")

    lines.extend(["", "## Accepted Changes", ""])
    lines.extend(f"- {change}" for change in report.accepted_changes)
    if not report.accepted_changes:
        lines.append("- None.")

    lines.extend(["", "## Rejected Changes", ""])
    lines.extend(f"- {change}" for change in report.rejected_changes)
    if not report.rejected_changes:
        lines.append("- None.")

    if report.candidate is not None:
        lines.extend(
            [
                "",
                "## Selected Candidate Metrics",
                "",
                (
                    f"- Tasks passed: **{report.candidate.tasks_passed}/"
                    f"{report.candidate.tasks_total}**"
                ),
                f"- Visible pass rate: **{report.candidate.visible_pass_rate:.0%}**",
                f"- Hidden pass rate: **{report.candidate.hidden_pass_rate:.0%}**",
                f"- Average risk score: **{report.candidate.average_risk_score:.1f}**",
            ]
        )
    return "\n".join(lines) + "\n"
