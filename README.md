# AgentDoctor

**CI for AI coding agents.**

AgentDoctor is a local-first CLI that helps maintainers make repositories safer and more reliable for Codex, Claude Code, GitHub Copilot, Cursor, and other coding agents.

It scans your repo, generates agent instructions, scores AI-generated patches, runs repo-specific agent evals, supports hidden regression tests, and produces review reports.

AgentDoctor is built around one practical question:

> Can you trust this coding agent in this repo?

```bash
agentdoctor scan
agentdoctor init --all
agentdoctor risk --diff HEAD
```

---

## Why AgentDoctor Exists

Coding agents are useful, but real teams still face the same problems:

- Agents edit too many files for a small task.
- Patches pass visible tests but break hidden assumptions.
- Generated files, CI, configs, dependency manifests, or public APIs get changed without warning.
- Repo conventions are ignored.
- Reviewers spend too much time working out whether an AI patch is safe.
- Teams write `AGENTS.md`, `CLAUDE.md`, or Copilot instructions, but rarely measure whether those instructions actually improve outcomes.

Traditional CI asks:

> Does the code pass tests?

AgentDoctor asks:

> Is this AI-generated patch safe, reviewable, repo-consistent, and properly verified?

AgentDoctor does not replace your coding agent or your CI. It adds a reliability and review layer around them.

---

## What AgentDoctor Does

AgentDoctor provides eight core capabilities:

1. **Repo scanner** — detects languages, package managers, test/lint/typecheck commands, CI files, public APIs, generated paths, dangerous paths, and readiness gaps.
2. **Instruction generator** — writes repo-specific `AGENTS.md`, `CLAUDE.md`, Copilot instructions, path-specific instructions, and `agentdoctor.yml`.
3. **Patch risk scorer** — scores AI-generated patches using deterministic, transparent rules.
4. **Task assistant** — lists, shows, validates, suggests, scaffolds, checks out, and grades eval tasks.
5. **Eval harness** — runs manual, command, or agent-adapter evals with visible tests, hidden tests, file constraints, and risk scoring.
6. **Hidden regression tests** — lets maintainers test whether agents pass real repo-specific invariants, not only visible tests.
7. **Reports** — renders Markdown, JSON, and static HTML reports for local review and sharing.
8. **GitHub Action** — comments on pull requests with risk findings and optional blocking thresholds.

`agentdoctor optimize` is experimental. It proposes instruction changes from eval failures and only applies changes when evaluation evidence improves.

---

## Quick Example

A docs-only patch:

```bash
agentdoctor risk --diff HEAD --format markdown
```

Example result:

```text
Score: 0/100
Level: low
Files changed: 1

Top Reasons:
- No risk signals detected.

Suggested Action:
- Proceed with normal review.
```

A patch touching source, dependency config, and CI without tests:

```text
Score: 60/100
Level: high

Top Reasons:
- Source files changed without test changes.
- CI workflow files changed.
- Dependency manifest changed.
- Infrastructure or deployment paths changed.

Suggested Action:
- Require senior or domain review and passing tests before merge.
```

This is the core value: AgentDoctor helps reviewers quickly separate ordinary AI patches from patches that deserve careful attention.

---

## Dogfooded on a Real Open-Source Repo

AgentDoctor was tested on `python-humanize/humanize`, a real Python package with tests, CI, docs, and package configuration.

In local testing, AgentDoctor correctly classified:

| Patch type | Result |
|---|---|
| Docs-only change | Low risk |
| Test-only Codex patch | Low risk |
| Source + tests patch | Low risk |
| Source + `pyproject.toml` + CI change without tests | High risk |
| Manual eval task with visible + hidden tests | Success |

This validates the core workflow:

```text
scan -> init -> risk -> task checkout -> task grade
```

The optimizer is still experimental and should be treated as a research feature until you have reliable before/after eval evidence in your own repo.

---

## Install

AgentDoctor is not on PyPI yet. Install directly from GitHub:

```bash
pip install "git+https://github.com/hashirsherwani/agentdoctor.git"
agentdoctor --help
```

Or, if you prefer an isolated CLI install:

```bash
pipx install "git+https://github.com/hashirsherwani/agentdoctor.git"
agentdoctor --help
```

For local development:

```bash
git clone https://github.com/hashirsherwani/agentdoctor.git
cd agentdoctor
python -m venv .venv
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Then install in editable mode:

```bash
pip install -e ".[dev]"
agentdoctor --help
```

---

## 5-Minute Quickstart

Run this inside any repo you want to make agent-ready:

```bash
agentdoctor scan
agentdoctor init --all --dry-run
agentdoctor init --all
```

Then use Codex, Claude Code, Copilot, Cursor, or your coding agent normally.

After the agent changes code:

```bash
agentdoctor risk --diff HEAD --format markdown
```

For a pull request branch:

```bash
agentdoctor risk --diff origin/main...HEAD --format markdown
```

For new untracked files during local work:

```bash
agentdoctor risk --diff HEAD --include-untracked --format markdown
```

---

## Core Workflow

```text
1. agentdoctor scan
   Understand whether the repo is agent-ready.

2. agentdoctor init --all
   Generate AGENTS.md, CLAUDE.md, Copilot instructions, and agentdoctor.yml.

3. Use Codex / Claude Code / Copilot / Cursor normally.

4. agentdoctor risk --diff HEAD
   Score the AI-generated patch before human review.

5. agentdoctor task scaffold / task validate
   Create repo-specific agent eval tasks.

6. agentdoctor task checkout / task grade
   Run a manual agent task and grade the resulting patch.

7. agentdoctor eval
   Run agent reliability evals across a task set.

8. agentdoctor report
   Produce Markdown, JSON, or HTML reports.
```

---

## Commands

```bash
agentdoctor scan
agentdoctor scan --json

agentdoctor init --all --dry-run
agentdoctor init --all
agentdoctor init --all --force

agentdoctor risk --diff HEAD --format markdown
agentdoctor risk --diff origin/main...HEAD --format json
agentdoctor risk --patch patch.diff --format markdown
agentdoctor risk --diff HEAD --include-untracked

agentdoctor task list
agentdoctor task show <task_id>
agentdoctor task validate
agentdoctor task suggest
agentdoctor task scaffold --title "Add parser edge case coverage"
agentdoctor task checkout <task_id>
agentdoctor task grade <task_id> --diff HEAD

agentdoctor eval --agent manual --tasks .agentdoctor/tasks
agentdoctor eval --agent command --agent-command "python tests/fixtures/fake_agent.py {prompt_file} {repo_dir}"

agentdoctor report --html --output .agentdoctor/reports/dashboard.html
agentdoctor doctor
```

If available in your installed version:

```bash
agentdoctor optimize --agent manual --split train
```

See `docs/COMMANDS.md` for the full command guide.

---

## 1. Repo Scanner

```bash
agentdoctor scan
agentdoctor scan --json
```

The scanner detects:

- languages
- package managers
- frameworks
- test commands
- lint commands
- typecheck commands
- docs commands
- benchmark/performance commands
- GitHub Actions workflows
- generated paths
- public API paths
- dangerous paths
- existing agent instruction files
- missing eval tasks
- readiness score

Example output:

```text
Readiness:        70/100
Languages:        python
Tests:            tox, tox -e py
Docs:             tox -e docs
Benchmarks:       pytest tests/test_benchmarks.py --codspeed
Lint:             ruff check .
Typecheck:        tox -e mypy
Public APIs:      src/package/__init__.py
High-risk paths:  .github/workflows/*
```

AgentDoctor separates normal tests from docs, typecheck, lint, and benchmark commands so generated instructions do not tell agents to run the wrong verification command.

---

## 2. Instruction Generator

```bash
agentdoctor init --all
agentdoctor init --all --dry-run
agentdoctor init --all --force
```

AgentDoctor can generate:

```text
AGENTS.md
CLAUDE.md
.github/copilot-instructions.md
.github/instructions/tests.instructions.md
.github/instructions/python.instructions.md
agentdoctor.yml
.agentdoctor/tasks/example_task.yml
```

These files tell coding agents:

- how to set up the repo
- which tests to run
- which lint/typecheck/docs commands exist
- which benchmark commands are optional
- which paths are generated
- which paths are dangerous
- which files define public APIs
- how to make small, reviewable patches
- when to add tests
- what not to edit unless explicitly requested

Existing files are skipped unless `--force` is passed.

---

## 3. Patch Risk Scorer

```bash
agentdoctor risk --diff HEAD
agentdoctor risk --diff origin/main...HEAD
agentdoctor risk --patch patch.diff
agentdoctor risk --format markdown
agentdoctor risk --format json
agentdoctor risk --include-untracked
```

Risk scores are transparent review-prioritization signals, not correctness proofs.

AgentDoctor flags signals such as:

- source files changed without tests
- public API paths changed
- CI workflows changed
- dependency manifests changed
- generated files touched
- infrastructure/deployment paths touched
- broad exception handling
- `eval` / `exec`
- subprocess or shell usage
- too many files touched
- forbidden paths touched
- docs-only changes
- test-only changes

Example report:

```markdown
# AgentDoctor Risk Report

- Score: **60/100**
- Level: **high**
- Files changed: **3**

## Top Reasons

- **+15** `source-without-tests`: Source files changed without test changes.
- **+15** `ci-workflow`: CI workflow files changed.
- **+15** `dependency-manifest`: Dependency manifest changed.
- **+15** `infra-deploy-path`: Infrastructure or deployment paths changed.

## Suggested Action

- Require senior or domain review and passing tests before merge.
```

---

## 4. Eval Tasks

Eval tasks are YAML files under `.agentdoctor/tasks` or another path passed with `--tasks`.

They define:

- prompt given to the agent
- visible tests
- hidden tests
- expected files
- allowed files
- forbidden files
- risk expectations
- success criteria

Useful commands:

```bash
agentdoctor task scaffold --title "Add parser edge case coverage"
agentdoctor task validate
agentdoctor task list
agentdoctor task show <task_id>
agentdoctor task checkout <task_id>
agentdoctor task grade <task_id> --diff HEAD
```

Example task:

```yaml
id: metric_regression
title: Add metric microfarad regression test
prompt: |
  Add a small regression test for `humanize.number.metric` showing that
  `metric(220e-6, "F")` returns `"220 μF"`.

  Keep the patch minimal. Prefer changing only tests. Do not modify source unless
  the test reveals an actual bug.

type: test-addition
difficulty: easy
split: train

visible_tests:
  - "python -m pytest tests/test_number.py -q -p no:cacheprovider"

hidden_tests:
  - "python -m pytest .agentdoctor/hidden/test_metric_regression_hidden.py -q -p no:cacheprovider"

expected_files:
  - "tests/test_number.py"

allowed_files:
  - "tests/**"

forbidden_files:
  - "src/**"
  - "pyproject.toml"
  - ".github/**"

risk_expectations:
  max_files_touched: 2
  max_risk_score: 30
  require_tests: true
  public_api_change_allowed: false

success:
  visible_tests_pass: true
  hidden_tests_pass: true
  risk_below: 30
  forbidden_files_untouched: true
  expected_files_touched: true
```

---

## 5. Hidden Regression Tests

AgentDoctor supports hidden tests for serious reliability evals.

The agent receives the task prompt and visible tests. Hidden tests are used during grading. Hidden tests should check semantic correctness and repo invariants, not brittle formatting details.

This helps catch cases where an agent:

- passes visible tests but breaks edge cases
- overfits to obvious tests
- edits forbidden files
- modifies public APIs unnecessarily
- changes source when only tests were requested
- creates broad patches for a narrow task

Example grading result:

```json
{
  "task_id": "metric_regression",
  "agent": "manual",
  "visible_pass": true,
  "hidden_pass": true,
  "risk_score": 0,
  "risk_level": "low",
  "files_touched": 1,
  "loc_changed": 1,
  "forbidden_files_touched": [],
  "tests_added": true,
  "success": true,
  "failure_modes": []
}
```

---

## 6. Manual Agent Eval Workflow

Manual mode works with any coding agent.

```bash
agentdoctor task checkout metric_regression
```

Then run your agent with the generated prompt.

After the agent leaves an uncommitted patch:

```bash
agentdoctor task grade metric_regression --diff HEAD
```

If the agent committed the patch:

```bash
agentdoctor task grade metric_regression --diff HEAD~1..HEAD
```

This grades:

- visible test pass/fail
- hidden test pass/fail
- risk score
- forbidden files touched
- expected files touched
- tests added
- overall success
- failure modes

---

## 7. Eval Harness

```bash
agentdoctor eval --agent manual
agentdoctor eval --agent command --agent-command "python fake_agent.py {prompt_file} {repo_dir}"
agentdoctor eval --agent codex
```

The eval harness can run coding-agent tasks and produce structured results.

It supports:

- manual agent workflow
- command adapter
- Codex adapter, if configured in your build
- isolated workspaces
- visible tests
- hidden tests
- risk scoring
- file constraints
- artifacts and logs
- JSON/Markdown/HTML reporting

---

## 8. Experimental: AGENTS.md Optimization

Some builds expose:

```bash
agentdoctor optimize
```

The optimizer is experimental.

It uses eval failures to propose repo-instruction changes, then evaluates whether those changes improve outcomes before applying them.

It can identify failure modes such as:

- wrong module edited
- wrong test command used
- generated file touched
- public API changed
- source changed without tests
- hidden invariant broken
- patch too large
- forbidden file touched

Then it proposes instruction changes and evaluates whether they improve outcomes.

The goal is not to write a prettier `AGENTS.md`.

The goal is to answer:

> Did better repo instructions make the agent produce safer, smaller, more correct patches?

Important:

- Do not treat optimizer output as automatically correct.
- Review proposed instruction changes before committing them.
- Optimizer results depend heavily on task quality.
- A good optimizer proof requires before/after improvement on held-out tasks.
- If the optimizer rejects a candidate, that is often the correct safe behavior.

If your installed build does not expose `agentdoctor optimize`, you can still use `scan`, `init`, `risk`, `task`, `eval`, and `report`.

---

## 9. Reports

```bash
agentdoctor report --html
agentdoctor report --markdown
agentdoctor report --json
```

Reports can include:

- readiness summary
- risk reports
- eval results
- visible vs hidden test pass rates
- failure modes
- patch bloat
- before/after instruction comparisons
- accepted/rejected optimizer changes, if optimizer is enabled

---

## 10. GitHub Action

AgentDoctor can run on pull requests.

Default mode should be comment-only so it helps reviewers without blocking merges.

Example:

```yaml
name: AgentDoctor

on:
  pull_request:

jobs:
  agentdoctor:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - uses: ./github_action
        with:
          diff-range: origin/${{ github.base_ref }}...HEAD
          fail-on: never
          comment: "true"
```

Use stricter modes only when your team is ready:

```yaml
fail-on: high
```

or:

```yaml
fail-on: critical
```

---

## Who Should Use AgentDoctor?

AgentDoctor is useful if you:

- use Codex, Claude Code, Copilot, Cursor, or other coding agents
- review AI-generated pull requests
- maintain an open-source repo receiving AI-generated patches
- want better `AGENTS.md`, `CLAUDE.md`, or Copilot instructions
- want to measure coding-agent reliability in your repo
- want hidden regression tests for agent tasks
- want a local-first review tool for private code

---

## What AgentDoctor Is Not

AgentDoctor is not:

- a coding agent
- a model
- a cloud service
- a replacement for human review
- a correctness proof
- a full security scanner
- a replacement for CI

It is a local reliability and review layer around coding agents.

---

## Supported Repos

Best supported in v1:

- Python
- TypeScript / JavaScript

Generic support:

- Git repos
- repos with common CI workflows
- repos with test/lint/typecheck commands
- repos using instruction files such as `AGENTS.md`, `CLAUDE.md`, or Copilot instructions

---

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check .
mypy src
python scripts/check_no_placeholders.py
```

Useful smoke checks:

```bash
agentdoctor --help
agentdoctor doctor
agentdoctor scan --json
agentdoctor init --all --dry-run
agentdoctor risk --diff HEAD --format markdown
agentdoctor task validate
agentdoctor eval --help
agentdoctor report --help
```

---

## Limitations

AgentDoctor v1 deliberately uses transparent heuristics rather than opaque LLM calls.

This means:

- risk scores are review-prioritization signals, not correctness proofs
- hidden tests must be written or approved by maintainers
- business/domain correctness remains the maintainer’s responsibility
- generated instructions should be reviewed before committing
- optimizer results depend on the quality of eval tasks
- local command detection may need repo-specific overrides in `agentdoctor.yml`

The benefit is that AgentDoctor is local-first, deterministic, auditable, and safe to run on private code.

---

## Recommended Rollout

Start locally:

```bash
agentdoctor scan
agentdoctor init --all --dry-run
agentdoctor init --all
agentdoctor risk --diff HEAD
```

Then add GitHub Action comment-only mode.

After that, create 3–5 repo-specific eval tasks.

Only once the reports are useful should you use stricter PR blocking or optimizer-driven instruction updates.

---

## Project Status

AgentDoctor is early-stage software. The most mature workflow is:

```text
scan -> init -> risk -> task validate/show/checkout/grade
```

The current priority is making the local developer experience reliable, useful, and low-noise on real repositories.
