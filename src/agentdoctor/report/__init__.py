"""Report collection and rendering for AgentDoctor."""

from agentdoctor.report.collector import ReportBundle, collect_report_bundle
from agentdoctor.report.html import render_html_dashboard
from agentdoctor.report.json import render_json_report
from agentdoctor.report.markdown import render_markdown_report

__all__ = [
    "ReportBundle",
    "collect_report_bundle",
    "render_html_dashboard",
    "render_json_report",
    "render_markdown_report",
]
