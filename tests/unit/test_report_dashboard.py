from __future__ import annotations

import json
from pathlib import Path

from agentdoctor.models import (
    CommandSet,
    EvalResult,
    EvalRunSummary,
    OptimizationReport,
    RepoScanResult,
    RiskLevel,
)
from agentdoctor.report.collector import ReportBundle, load_eval_summary
from agentdoctor.report.html import render_html_compare, render_html_dashboard
from agentdoctor.report.json import render_json_compare, render_json_report
from agentdoctor.report.markdown import render_markdown_compare, render_markdown_report


def _summary(run_id: str, passed: int, hidden: float, risk: float) -> EvalRunSummary:
    return EvalRunSummary(
        run_id=run_id,
        agent="command",
        tasks_total=2,
        tasks_passed=passed,
        visible_pass_rate=0.5,
        hidden_pass_rate=hidden,
        average_risk_score=risk,
        results=[
            EvalResult(
                task_id="task_one",
                agent="command",
                visible_pass=True,
                hidden_pass=hidden > 0,
                risk_score=int(risk),
                risk_level=RiskLevel.medium,
                files_touched=1,
                loc_changed=4,
                success=passed > 0,
                failure_modes=[] if passed > 0 else ["no_tests_added"],
            )
        ],
    )


def _bundle() -> ReportBundle:
    baseline = _summary("baseline", 0, 0.0, 52.0)
    candidate = _summary("candidate", 1, 0.5, 31.0)
    return ReportBundle(
        root=Path.cwd(),
        scan=RepoScanResult(
            root=str(Path.cwd()),
            languages=["python"],
            commands=CommandSet(test=["pytest"]),
            readiness_score=72,
        ),
        eval_summaries=[baseline],
        optimization_reports=[
            OptimizationReport(
                target_file="AGENTS.md",
                baseline=baseline,
                candidate=candidate,
                accepted_changes=["candidate-1: accepted - improved hidden pass rate"],
                rejected_changes=["candidate-2: rejected - risk worsened"],
                failure_taxonomy={"no_tests_added": 1},
            )
        ],
        artifact_paths=[".agentdoctor/runs/latest/summary.json"],
    )


def test_render_markdown_report_contains_dashboard_sections() -> None:
    markdown = render_markdown_report(_bundle())

    assert "# AgentDoctor Report" in markdown
    assert "## Repo Readiness" in markdown
    assert "## Visible vs Hidden Pass Rate" in markdown
    assert "## Raw Task Run Table" in markdown
    assert "candidate-1: accepted" in markdown


def test_render_json_report_is_parseable() -> None:
    payload = json.loads(render_json_report(_bundle()))

    assert payload["scan"]["readiness_score"] == 72
    assert payload["eval_summaries"][0]["run_id"] == "baseline"
    assert payload["optimization_reports"][0]["target_file"] == "AGENTS.md"


def test_render_html_dashboard_is_static_document() -> None:
    html = render_html_dashboard(_bundle())

    assert "<!doctype html>" in html
    assert "AgentDoctor Report" in html
    assert "Raw Task Run Table" in html
    assert "No optimization reports found" not in html


def test_compare_renderers_show_metric_deltas(tmp_path: Path) -> None:
    before = _summary("before", 0, 0.0, 70.0)
    after = _summary("after", 1, 0.5, 40.0)
    summary_path = tmp_path / "run" / "summary.json"
    summary_path.parent.mkdir()
    summary_path.write_text(json.dumps(before.model_dump(mode="json")), encoding="utf-8")

    assert load_eval_summary(summary_path).run_id == "before"
    assert "Hidden pass rate" in render_markdown_compare(before, after)
    assert json.loads(render_json_compare(before, after))["deltas"]["tasks_passed"] == 1
    assert "AgentDoctor Run Comparison" in render_html_compare(before, after)
