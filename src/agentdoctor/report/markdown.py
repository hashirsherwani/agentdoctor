"""Markdown report rendering."""

from __future__ import annotations

from collections import Counter

from agentdoctor.models import EvalRunSummary
from agentdoctor.report.collector import ReportBundle


def _pct(value: float) -> str:
    return f"{value:.0%}"


def _risk_distribution(bundle: ReportBundle) -> dict[str, int]:
    counts = Counter(str(report.level) for report in bundle.risk_reports)
    return {level: counts.get(level, 0) for level in ("low", "medium", "high", "critical")}


def _failure_taxonomy(bundle: ReportBundle) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for summary in bundle.eval_summaries:
        for result in summary.results:
            counts.update(result.failure_modes)
    for report in bundle.optimization_reports:
        counts.update(report.failure_taxonomy)
    return dict(sorted(counts.items()))


def _files_in_failures(bundle: ReportBundle) -> list[tuple[str, int]]:
    counts: Counter[str] = Counter()
    for report in bundle.risk_reports:
        if report.score > 0:
            counts.update(file.path for file in report.changed_files)
    return counts.most_common(10)


def render_markdown_report(bundle: ReportBundle) -> str:
    """Render the local AgentDoctor dashboard as Markdown."""

    risk_distribution = _risk_distribution(bundle)
    taxonomy = _failure_taxonomy(bundle)
    failure_files = _files_in_failures(bundle)
    lines = [
        "# AgentDoctor Report",
        "",
        "## Repo Readiness",
        "",
        f"- Root: `{bundle.scan.root}`",
        f"- Readiness score: **{bundle.scan.readiness_score}/100**",
        f"- Languages: {', '.join(bundle.scan.languages) or 'none detected'}",
        "- Test commands: "
        f"{', '.join(f'`{command}`' for command in bundle.scan.commands.test) or 'none detected'}",
        "",
        "## Patch Risk Distribution",
        "",
        *[f"- {level}: **{count}**" for level, count in risk_distribution.items()],
        "",
        "## Visible vs Hidden Pass Rate",
        "",
    ]
    if bundle.eval_summaries:
        for summary in bundle.eval_summaries:
            lines.append(
                f"- `{summary.run_id}` ({summary.agent}): "
                f"visible **{_pct(summary.visible_pass_rate)}**, "
                f"hidden **{_pct(summary.hidden_pass_rate)}**, "
                f"passed **{summary.tasks_passed}/{summary.tasks_total}**"
            )
    else:
        lines.append("- No eval summaries found.")

    lines.extend(["", "## Failure Taxonomy", ""])
    if taxonomy:
        lines.extend(f"- `{mode}`: {count}" for mode, count in taxonomy.items())
    else:
        lines.append("- No failures classified.")

    lines.extend(["", "## Patch Bloat Distribution", ""])
    bloat_scores = [
        report.patch_bloat_score
        for report in bundle.risk_reports
        if report.patch_bloat_score is not None
    ]
    if bloat_scores:
        lines.append(f"- Reports with bloat score: **{len(bloat_scores)}**")
        lines.append(f"- Average bloat score: **{sum(bloat_scores) / len(bloat_scores):.1f}**")
        lines.append(f"- Maximum bloat score: **{max(bloat_scores):.1f}**")
    else:
        lines.append("- No patch bloat data found.")

    lines.extend(["", "## Files Most Often Involved in Failures", ""])
    if failure_files:
        lines.extend(f"- `{path}`: {count}" for path, count in failure_files)
    else:
        lines.append("- No failed-risk file data found.")

    lines.extend(["", "## Before/After Instruction Comparison", ""])
    if bundle.optimization_reports:
        for report in bundle.optimization_reports:
            after = report.candidate
            if after is None:
                lines.append(
                    f"- `{report.target_file}`: no accepted candidate; baseline hidden pass "
                    f"**{_pct(report.baseline.hidden_pass_rate)}**"
                )
            else:
                hidden_delta = after.hidden_pass_rate - report.baseline.hidden_pass_rate
                risk_delta = after.average_risk_score - report.baseline.average_risk_score
                lines.append(
                    f"- `{report.target_file}`: hidden pass delta **{hidden_delta:+.0%}**, "
                    f"average risk delta **{risk_delta:+.1f}**"
                )
    else:
        lines.append("- No optimization reports found.")

    lines.extend(["", "## Accepted Instruction Changes", ""])
    accepted = [
        change
        for report in bundle.optimization_reports
        for change in report.accepted_changes
    ]
    lines.extend(f"- {change}" for change in accepted)
    if not accepted:
        lines.append("- None.")

    lines.extend(["", "## Rejected Instruction Changes", ""])
    rejected = [
        change
        for report in bundle.optimization_reports
        for change in report.rejected_changes
    ]
    lines.extend(f"- {change}" for change in rejected)
    if not rejected:
        lines.append("- None.")

    lines.extend(["", "## Raw Task Run Table", ""])
    task_rows = [
        result
        for summary in bundle.eval_summaries
        for result in summary.results
    ]
    if task_rows:
        lines.extend(
            [
                "| Task | Agent | Success | Visible | Hidden | Risk | Failures |",
                "| --- | --- | --- | --- | --- | ---: | --- |",
            ]
        )
        for result in task_rows:
            failures = ", ".join(result.failure_modes) or "none"
            lines.append(
                f"| `{result.task_id}` | {result.agent} | {result.success} | "
                f"{result.visible_pass} | {result.hidden_pass} | {result.risk_score} | {failures} |"
            )
    else:
        lines.append("- No task results found.")

    lines.extend(["", "## Artifacts", ""])
    if bundle.artifact_paths:
        lines.extend(f"- `{path}`" for path in bundle.artifact_paths)
    else:
        lines.append("- No saved AgentDoctor artifacts found.")
    if bundle.warnings:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in bundle.warnings)
    return "\n".join(lines) + "\n"


def render_markdown_compare(before: EvalRunSummary, after: EvalRunSummary) -> str:
    """Render a before/after eval summary comparison."""

    return "\n".join(
        [
            "# AgentDoctor Run Comparison",
            "",
            f"- Before: `{before.run_id}` ({before.agent})",
            f"- After: `{after.run_id}` ({after.agent})",
            "",
            "## Metric Deltas",
            "",
            f"- Tasks passed: **{after.tasks_passed - before.tasks_passed:+d}**",
            f"- Visible pass rate: **{after.visible_pass_rate - before.visible_pass_rate:+.0%}**",
            f"- Hidden pass rate: **{after.hidden_pass_rate - before.hidden_pass_rate:+.0%}**",
            "- Average risk score: "
            f"**{after.average_risk_score - before.average_risk_score:+.1f}**",
        ]
    ) + "\n"
