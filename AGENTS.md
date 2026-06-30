# AGENTS.md - Maintaining AgentDoctor

AgentDoctor is a local-first Python CLI for repository scanning, agent instruction
generation, patch risk scoring, eval task workflows, optimization reports, and
GitHub Action integration.

## Repository Guidance

- Keep changes small, deterministic, and easy to review.
- Preserve offline behavior for scan, init, risk, eval, task, optimize, report, and
  doctor workflows unless a command explicitly runs a user-provided external tool.
- Prefer transparent rule-based logic over opaque model calls.
- Keep CLI output useful for humans and stable for JSON automation.
- Use pydantic models for structured config, task, result, and report data.
- Keep dependency additions modest and justified.

## Setup

```bash
pip install -e ".[dev]"
```

## Verification

Run the narrowest relevant tests first, then broaden when shared behavior changes.

```bash
pytest
ruff check .
mypy src
```

Useful CLI smoke checks:

```bash
agentdoctor --help
agentdoctor scan --json
agentdoctor init --dry-run
agentdoctor risk --diff HEAD --format markdown
```

## Project Map

- `src/agentdoctor/cli.py` defines the Typer command surface.
- `src/agentdoctor/models.py` contains shared pydantic models.
- `src/agentdoctor/config.py` loads `agentdoctor.yml` with defaults.
- `src/agentdoctor/scan/` detects repo facts and readiness gaps.
- `src/agentdoctor/instructions/` renders agent instruction files.
- `src/agentdoctor/diff/` parses patches and extracts risk features.
- `src/agentdoctor/risk/` scores patches and renders risk reports.
- `src/agentdoctor/eval/` loads tasks, runs isolated evals, and grades results.
- `src/agentdoctor/agents/` contains manual, command, and Codex adapters.
- `src/agentdoctor/optimize/` classifies failures and evaluates instruction edits.
- `src/agentdoctor/report/` renders Markdown, JSON, and static HTML reports.
- `src/agentdoctor/integrations/` contains CI and PR-comment helpers.
- `tests/` contains unit, integration, fixture, and CLI coverage.
- `docs/`, `examples/`, `schemas/`, and `github_action/` are public release assets.

## Risk Areas

- Eval worktree isolation must not modify the user's active working tree.
- Hidden tests must stay hidden from agents until grading.
- External agent adapters must fail clearly when unavailable.
- Risk scoring must remain deterministic and explainable.
- Generated files, build artifacts, caches, and local reports should stay ignored.

## Release Hygiene

- Do not commit local `.agentdoctor/runs/`, `.agentdoctor/reports/`,
  `.agentdoctor/manual/`, `.agentdoctor/optimization/`, caches, virtualenvs, build
  outputs, or generated packaging artifacts.
- Keep README links focused on public docs and product files.
- Avoid stale internal build-pack/spec references in public documentation.
