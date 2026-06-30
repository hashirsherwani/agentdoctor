from __future__ import annotations

from agentdoctor.models import ChangedFile, ChangeStatus, RiskLevel, RiskReason, RiskReport
from agentdoctor.risk.report import render_risk_markdown


def test_render_risk_markdown_contains_review_sections() -> None:
    report = RiskReport(
        score=42,
        level=RiskLevel.medium,
        reasons=[
            RiskReason(
                code="public-api",
                message="Public API files were touched.",
                points=18,
                files=["src/pkg/api.py"],
            )
        ],
        changed_files=[
            ChangedFile(
                path="src/pkg/api.py",
                status=ChangeStatus.modified,
                additions=3,
                deletions=1,
            )
        ],
        patch_bloat_score=4.0,
        risky_paths_touched=["src/pkg/api.py"],
        reviewer_focus=["Check compatibility."],
        suggested_actions=["Use focused reviewer attention before merge."],
    )

    markdown = render_risk_markdown(report)

    assert "# AgentDoctor Risk Report" in markdown
    assert "## Top Reasons" in markdown
    assert "## Reviewer Focus" in markdown
    assert "`src/pkg/api.py`" in markdown
