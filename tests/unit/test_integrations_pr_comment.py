from __future__ import annotations

from agentdoctor.integrations.pr_comment import COMMENT_MARKER, render_pr_comment
from agentdoctor.models import ChangedFile, ChangeStatus, RiskLevel, RiskReason, RiskReport
from agentdoctor.risk.report import render_risk_report


def _report() -> RiskReport:
    return RiskReport(
        score=67,
        level=RiskLevel.high,
        reasons=[
            RiskReason(
                code="source-without-tests",
                message="Source files changed without test changes.",
                points=15,
                files=["src/pkg/api.py"],
            )
        ],
        changed_files=[
            ChangedFile(
                path="src/pkg/api.py",
                status=ChangeStatus.modified,
                additions=8,
                deletions=2,
            )
        ],
        patch_bloat_score=10.0,
        risky_paths_touched=["src/pkg/api.py"],
        reviewer_focus=["Check public API compatibility."],
        suggested_actions=["Require senior or domain review and passing tests before merge."],
    )


def test_render_pr_comment_is_compact_github_markdown() -> None:
    comment = render_pr_comment(_report(), artifact_name="agentdoctor-risk")

    assert comment.startswith(COMMENT_MARKER)
    assert "## AgentDoctor Patch Risk" in comment
    assert "**67/100** risk score, **high** level." in comment
    assert "`source-without-tests`" in comment
    assert "Full machine-readable and Markdown reports" in comment


def test_risk_report_supports_github_format_alias() -> None:
    comment = render_risk_report(_report(), "github")

    assert COMMENT_MARKER in comment
    assert "Suggested Next Step" in comment
