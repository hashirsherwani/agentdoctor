"""GitHub pull request comment rendering."""

from __future__ import annotations

from agentdoctor.models import RiskLevel, RiskReport

COMMENT_MARKER = "<!-- agentdoctor:risk-comment -->"


def _badge_for_level(level: RiskLevel | str) -> str:
    value = str(level)
    if value == "critical":
        return "critical"
    if value == "high":
        return "high"
    if value == "medium":
        return "medium"
    return "low"


def _format_list(items: list[str], empty: str, limit: int = 6) -> list[str]:
    if not items:
        return [f"- {empty}"]
    visible = items[:limit]
    lines = [f"- {item}" for item in visible]
    remaining = len(items) - len(visible)
    if remaining > 0:
        lines.append(f"- ...and {remaining} more")
    return lines


def render_pr_comment(report: RiskReport, artifact_name: str | None = None) -> str:
    """Render a compact GitHub PR comment for a risk report."""

    lines = [
        COMMENT_MARKER,
        "## AgentDoctor Patch Risk",
        "",
        f"**{report.score}/100** risk score, **{_badge_for_level(report.level)}** level.",
        "",
        "| Files changed | Risky paths | Patch bloat |",
        "|---:|---:|---:|",
        (
            f"| {len(report.changed_files)} | {len(report.risky_paths_touched)} | "
            f"{report.patch_bloat_score or 0:.1f} LOC/file |"
        ),
        "",
        "### Top Reasons",
    ]
    if report.reasons:
        for reason in report.reasons[:5]:
            files = f" ({', '.join(reason.files[:3])})" if reason.files else ""
            lines.append(f"- **+{reason.points}** `{reason.code}`: {reason.message}{files}")
    else:
        lines.append("- No risk signals detected.")

    lines.extend(["", "### Reviewer Focus"])
    lines.extend(_format_list(report.reviewer_focus, "Normal review."))

    lines.extend(["", "### Suggested Next Step"])
    lines.extend(_format_list(report.suggested_actions, "Proceed with normal review.", limit=3))

    if artifact_name:
        lines.extend(
            [
                "",
                "Full machine-readable and Markdown reports are available in the "
                f"`{artifact_name}` workflow artifact.",
            ]
        )
    return "\n".join(lines) + "\n"
