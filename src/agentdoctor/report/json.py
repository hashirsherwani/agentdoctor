"""Machine-readable report rendering."""

from __future__ import annotations

import json
from typing import Any

from agentdoctor.models import EvalRunSummary
from agentdoctor.report.collector import ReportBundle


def report_payload(bundle: ReportBundle) -> dict[str, Any]:
    """Return a stable JSON-serializable dashboard payload."""

    return {
        "root": str(bundle.root),
        "scan": bundle.scan.model_dump(mode="json"),
        "risk_reports": [report.model_dump(mode="json") for report in bundle.risk_reports],
        "eval_summaries": [summary.model_dump(mode="json") for summary in bundle.eval_summaries],
        "optimization_reports": [
            report.model_dump(mode="json") for report in bundle.optimization_reports
        ],
        "artifact_paths": bundle.artifact_paths,
        "warnings": bundle.warnings,
    }


def compare_payload(before: EvalRunSummary, after: EvalRunSummary) -> dict[str, Any]:
    """Return deterministic metric deltas for two eval summaries."""

    return {
        "before": before.model_dump(mode="json"),
        "after": after.model_dump(mode="json"),
        "deltas": {
            "tasks_passed": after.tasks_passed - before.tasks_passed,
            "visible_pass_rate": after.visible_pass_rate - before.visible_pass_rate,
            "hidden_pass_rate": after.hidden_pass_rate - before.hidden_pass_rate,
            "average_risk_score": after.average_risk_score - before.average_risk_score,
        },
    }


def render_json_report(bundle: ReportBundle) -> str:
    """Render a full report bundle as parseable JSON."""

    return json.dumps(report_payload(bundle), indent=2) + "\n"


def render_json_compare(before: EvalRunSummary, after: EvalRunSummary) -> str:
    """Render eval comparison data as parseable JSON."""

    return json.dumps(compare_payload(before, after), indent=2) + "\n"
