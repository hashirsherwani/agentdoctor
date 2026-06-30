"""Risk report renderers."""

from __future__ import annotations

import json

from rich.console import Console
from rich.table import Table

from agentdoctor.integrations.pr_comment import render_pr_comment
from agentdoctor.models import RiskReport


def render_risk_json(report: RiskReport) -> str:
    return json.dumps(report.model_dump(mode="json"), indent=2) + "\n"


def render_risk_markdown(report: RiskReport) -> str:
    lines = [
        "# AgentDoctor Risk Report",
        "",
        f"- Score: **{report.score}/100**",
        f"- Level: **{report.level}**",
        f"- Files changed: **{len(report.changed_files)}**",
        "",
        "## Top Reasons",
        "",
    ]
    if report.reasons:
        lines.extend(
            f"- **+{reason.points}** `{reason.code}`: {reason.message}"
            + (f" ({', '.join(reason.files[:5])})" if reason.files else "")
            for reason in report.reasons[:10]
        )
    else:
        lines.append("- No risk signals detected.")
    lines.extend(["", "## Changed Files", ""])
    if report.changed_files:
        for file in report.changed_files:
            lines.append(
                f"- `{file.path}`: {file.status}, +{file.additions}/-{file.deletions}"
            )
    else:
        lines.append("- No changed files detected.")
    lines.extend(["", "## Risky Paths Touched", ""])
    if report.risky_paths_touched:
        lines.extend(f"- `{path}`" for path in report.risky_paths_touched)
    else:
        lines.append("- None.")
    lines.extend(["", "## Reviewer Focus", ""])
    if report.reviewer_focus:
        lines.extend(f"- {item}" for item in report.reviewer_focus)
    else:
        lines.append("- Normal review.")
    lines.extend(["", "## Suggested Action", ""])
    lines.extend(f"- {item}" for item in report.suggested_actions)
    return "\n".join(lines) + "\n"


def render_risk_text(report: RiskReport) -> str:
    console = Console(record=True, width=100)
    table = Table(title="AgentDoctor risk")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("Score", f"{report.score}/100")
    table.add_row("Level", str(report.level))
    table.add_row("Files", str(len(report.changed_files)))
    table.add_row("Risky paths", "\n".join(report.risky_paths_touched) or "none")
    console.print(table)
    console.print("\n[bold]Top reasons[/bold]")
    if report.reasons:
        for reason in report.reasons[:8]:
            files = f" ({', '.join(reason.files[:3])})" if reason.files else ""
            console.print(f"- +{reason.points} {reason.code}: {reason.message}{files}")
    else:
        console.print("- No risk signals detected.")
    console.print("\n[bold]Suggested action[/bold]")
    for action in report.suggested_actions:
        console.print(f"- {action}")
    return console.export_text()


def render_risk_report(report: RiskReport, format_: str) -> str:
    selected = format_.lower()
    if selected == "json":
        return render_risk_json(report)
    if selected == "markdown":
        return render_risk_markdown(report)
    if selected in {"github", "pr-comment", "comment"}:
        return render_pr_comment(report, artifact_name="agentdoctor-risk")
    if selected == "text":
        return render_risk_text(report)
    msg = "Unsupported risk format. Use text, markdown, github, or json."
    raise ValueError(msg)
