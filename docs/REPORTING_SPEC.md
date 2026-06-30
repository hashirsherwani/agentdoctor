# Reporting Specification

AgentDoctor must output reports for humans and machines.

## Formats

- text: terminal via Rich
- markdown: GitHub comments/docs
- json: automation
- html: local dashboard

## Report files

Scan:

- `scan.json`
- `scan.md`

Risk:

- `risk.json`
- `risk.md`

Eval:

- `eval_summary.json`
- `eval_summary.md`
- `eval_report.html`

Optimize:

- `optimization_report.json`
- `optimization_report.md`
- `optimization_report.html`

## HTML dashboard

Static single file. No server. No external assets required.

Sections:

1. Summary cards
2. Readiness findings
3. Risk reasons
4. Task results table
5. Failure taxonomy table
6. Before/after metrics
7. Accepted/rejected instructions
8. Raw artifact paths
