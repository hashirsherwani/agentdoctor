"""Static HTML dashboard rendering."""

from __future__ import annotations

from html import escape

from agentdoctor.models import EvalRunSummary
from agentdoctor.report.collector import ReportBundle
from agentdoctor.report.markdown import _failure_taxonomy, _files_in_failures, _risk_distribution


def _pct(value: float) -> str:
    return f"{value:.0%}"


def _li(items: list[str], empty: str = "None.") -> str:
    if not items:
        return f"<li>{escape(empty)}</li>"
    return "".join(f"<li>{escape(item)}</li>" for item in items)


def _metric_card(label: str, value: str, detail: str = "") -> str:
    return (
        '<section class="card">'
        f"<span>{escape(label)}</span>"
        f"<strong>{escape(value)}</strong>"
        f"<small>{escape(detail)}</small>"
        "</section>"
    )


def render_html_dashboard(bundle: ReportBundle) -> str:
    """Render a self-contained local HTML dashboard."""

    risk_distribution = _risk_distribution(bundle)
    taxonomy = _failure_taxonomy(bundle)
    failure_files = _files_in_failures(bundle)
    latest_eval = bundle.eval_summaries[-1] if bundle.eval_summaries else None
    cards = [
        _metric_card(
            "Readiness",
            f"{bundle.scan.readiness_score}/100",
            ", ".join(bundle.scan.languages),
        ),
        _metric_card("Risk reports", str(len(bundle.risk_reports)), "local artifacts found"),
        _metric_card(
            "Visible pass",
            _pct(latest_eval.visible_pass_rate) if latest_eval else "n/a",
            latest_eval.run_id if latest_eval else "no eval summary",
        ),
        _metric_card(
            "Hidden pass",
            _pct(latest_eval.hidden_pass_rate) if latest_eval else "n/a",
            latest_eval.agent if latest_eval else "no eval summary",
        ),
    ]
    risk_rows = "".join(
        f"<tr><td>{escape(level)}</td><td>{count}</td></tr>"
        for level, count in risk_distribution.items()
    )
    taxonomy_rows = "".join(
        f"<tr><td>{escape(mode)}</td><td>{count}</td></tr>" for mode, count in taxonomy.items()
    ) or '<tr><td colspan="2">No failures classified.</td></tr>'
    failure_file_rows = "".join(
        f"<tr><td>{escape(path)}</td><td>{count}</td></tr>" for path, count in failure_files
    ) or '<tr><td colspan="2">No failed-risk file data found.</td></tr>'
    task_rows = "".join(
        "<tr>"
        f"<td>{escape(result.task_id)}</td>"
        f"<td>{escape(result.agent)}</td>"
        f"<td>{result.success}</td>"
        f"<td>{result.visible_pass}</td>"
        f"<td>{result.hidden_pass}</td>"
        f"<td>{result.risk_score}</td>"
        f"<td>{escape(', '.join(result.failure_modes) or 'none')}</td>"
        "</tr>"
        for summary in bundle.eval_summaries
        for result in summary.results
    ) or '<tr><td colspan="7">No task results found.</td></tr>'
    optimization_blocks = "".join(
        "<article>"
        f"<h3>{escape(report.target_file)}</h3>"
        f"<p>Baseline hidden pass: <strong>{_pct(report.baseline.hidden_pass_rate)}</strong></p>"
        + (
            "<p>Selected hidden pass: "
            f"<strong>{_pct(report.candidate.hidden_pass_rate)}</strong></p>"
            if report.candidate
            else "<p>No accepted candidate.</p>"
        )
        + f"<h4>Accepted</h4><ul>{_li(report.accepted_changes)}</ul>"
        + f"<h4>Rejected</h4><ul>{_li(report.rejected_changes)}</ul>"
        + "</article>"
        for report in bundle.optimization_reports
    ) or "<p>No optimization reports found.</p>"
    artifacts = "".join(f"<li><code>{escape(path)}</code></li>" for path in bundle.artifact_paths)
    warnings = "".join(f"<li>{escape(warning)}</li>" for warning in bundle.warnings)
    readiness_findings = _li(
        [finding.message for finding in bundle.scan.findings],
        "No readiness findings.",
    )
    eval_rows = "".join(
        "<tr>"
        f"<td>{escape(summary.run_id)}</td>"
        f"<td>{escape(summary.agent)}</td>"
        f"<td>{_pct(summary.visible_pass_rate)}</td>"
        f"<td>{_pct(summary.hidden_pass_rate)}</td>"
        f"<td>{summary.tasks_passed}/{summary.tasks_total}</td>"
        "</tr>"
        for summary in bundle.eval_summaries
    ) or '<tr><td colspan="5">No eval summaries found.</td></tr>'
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AgentDoctor Report</title>
  <style>
    :root {{ color-scheme: light; font-family: Inter, Segoe UI, Arial, sans-serif; }}
    body {{ margin: 0; background: #f7f8fa; color: #16181d; }}
    header {{ background: #ffffff; border-bottom: 1px solid #d9dee7; padding: 28px 36px; }}
    main {{ max-width: 1120px; margin: 0 auto; padding: 28px 20px 48px; }}
    h1, h2, h3 {{ margin: 0 0 12px; }}
    h1 {{ font-size: 30px; }}
    h2 {{ font-size: 20px; margin-top: 30px; }}
    p {{ line-height: 1.5; }}
    .cards {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 12px;
    }}
    .card {{ background: #fff; border: 1px solid #d9dee7; border-radius: 8px; padding: 16px; }}
    .card span, .card small {{ display: block; color: #5a6472; }}
    .card strong {{ display: block; font-size: 28px; margin: 6px 0; }}
    section.panel {{
      background: #fff;
      border: 1px solid #d9dee7;
      border-radius: 8px;
      padding: 18px;
      margin-top: 16px;
    }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    th, td {{
      border-bottom: 1px solid #e6e9ef;
      padding: 9px 8px;
      text-align: left;
      vertical-align: top;
    }}
    th {{ background: #eef2f7; color: #2d3440; }}
    code {{ background: #eef2f7; padding: 2px 5px; border-radius: 4px; }}
    ul {{ padding-left: 20px; }}
  </style>
</head>
<body>
  <header>
    <h1>AgentDoctor Report</h1>
    <p>Local static dashboard for <code>{escape(str(bundle.root))}</code></p>
  </header>
  <main>
    <div class="cards">{''.join(cards)}</div>
    <section class="panel">
      <h2>Repo Readiness Score</h2>
      <p><strong>{bundle.scan.readiness_score}/100</strong></p>
      <ul>{readiness_findings}</ul>
    </section>
    <section class="panel">
      <h2>Patch Risk Distribution</h2>
      <table><thead><tr><th>Level</th><th>Count</th></tr></thead><tbody>{risk_rows}</tbody></table>
    </section>
    <section class="panel">
      <h2>Visible vs Hidden Pass Rate</h2>
      <table><thead><tr><th>Run</th><th>Agent</th><th>Visible</th><th>Hidden</th><th>Passed</th></tr></thead><tbody>
      {eval_rows}
      </tbody></table>
    </section>
    <section class="panel">
      <h2>Failure Taxonomy</h2>
      <table>
        <thead><tr><th>Failure mode</th><th>Count</th></tr></thead>
        <tbody>{taxonomy_rows}</tbody>
      </table>
    </section>
    <section class="panel">
      <h2>Patch Bloat Distribution</h2>
      <p>{escape(_patch_bloat_summary(bundle))}</p>
    </section>
    <section class="panel">
      <h2>Files Most Often Involved in Failures</h2>
      <table><thead><tr><th>File</th><th>Count</th></tr></thead><tbody>{failure_file_rows}</tbody></table>
    </section>
    <section class="panel">
      <h2>Before/After Instruction Comparison</h2>
      {optimization_blocks}
    </section>
    <section class="panel">
      <h2>Raw Task Run Table</h2>
      <table><thead><tr><th>Task</th><th>Agent</th><th>Success</th><th>Visible</th><th>Hidden</th><th>Risk</th><th>Failures</th></tr></thead><tbody>{task_rows}</tbody></table>
    </section>
    <section class="panel">
      <h2>Raw Artifact Paths</h2>
      <ul>{artifacts or '<li>No saved AgentDoctor artifacts found.</li>'}</ul>
      {f'<h3>Warnings</h3><ul>{warnings}</ul>' if warnings else ''}
    </section>
  </main>
</body>
</html>
"""


def _patch_bloat_summary(bundle: ReportBundle) -> str:
    scores = [
        report.patch_bloat_score
        for report in bundle.risk_reports
        if report.patch_bloat_score is not None
    ]
    if not scores:
        return "No patch bloat data found."
    return (
        f"{len(scores)} reports, average {sum(scores) / len(scores):.1f}, "
        f"maximum {max(scores):.1f}."
    )


def render_html_compare(before: EvalRunSummary, after: EvalRunSummary) -> str:
    """Render a static HTML comparison for two eval summaries."""

    rows = [
        (
            "Tasks passed",
            f"{before.tasks_passed}",
            f"{after.tasks_passed}",
            f"{after.tasks_passed - before.tasks_passed:+d}",
        ),
        (
            "Visible pass rate",
            _pct(before.visible_pass_rate),
            _pct(after.visible_pass_rate),
            f"{after.visible_pass_rate - before.visible_pass_rate:+.0%}",
        ),
        (
            "Hidden pass rate",
            _pct(before.hidden_pass_rate),
            _pct(after.hidden_pass_rate),
            f"{after.hidden_pass_rate - before.hidden_pass_rate:+.0%}",
        ),
        (
            "Average risk score",
            f"{before.average_risk_score:.1f}",
            f"{after.average_risk_score:.1f}",
            f"{after.average_risk_score - before.average_risk_score:+.1f}",
        ),
    ]
    body = "".join(
        f"<tr><td>{escape(label)}</td><td>{escape(old)}</td>"
        f"<td>{escape(new)}</td><td>{escape(delta)}</td></tr>"
        for label, old, new, delta in rows
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>AgentDoctor Run Comparison</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:32px;color:#16181d}}
table{{border-collapse:collapse;width:100%;max-width:820px}}
th,td{{border-bottom:1px solid #d9dee7;padding:10px;text-align:left}}
th{{background:#eef2f7}}
</style>
</head>
<body>
<h1>AgentDoctor Run Comparison</h1>
<p><strong>Before:</strong> <code>{escape(before.run_id)}</code></p>
<p><strong>After:</strong> <code>{escape(after.run_id)}</code></p>
<table><thead><tr><th>Metric</th><th>Before</th><th>After</th><th>Delta</th></tr></thead><tbody>{body}</tbody></table>
</body></html>
"""
