# AgentDoctor Commands

AgentDoctor is local-first. The core scan, init, risk, eval with manual/command adapters,
optimize, report, and task-authoring commands run without API keys.

## scan

```bash
agentdoctor scan
agentdoctor scan --json
agentdoctor scan --format markdown --output scan.md
```

Scans languages, package managers, CI files, generated paths, risky paths, public APIs,
agent instruction files, and likely install/test/lint/typecheck commands.

## init

```bash
agentdoctor init --all --dry-run
agentdoctor init --all
agentdoctor init --target codex
agentdoctor init --target claude
agentdoctor init --target copilot
```

Generates repo-specific agent instructions, `agentdoctor.yml`, Copilot instruction files,
and an example eval task. Existing files are preserved unless `--force` is used.

## risk

```bash
agentdoctor risk --diff origin/main...HEAD --format markdown
agentdoctor risk --patch patch.diff --format json
agentdoctor risk --diff HEAD~1..HEAD --fail-on high
```

Scores patch risk with deterministic rules documented in `docs/RISK_SCORING.md`.

## eval

```bash
agentdoctor eval --agent manual --tasks .agentdoctor/tasks
agentdoctor eval --agent command --agent-command "python tests/fixtures/fake_agent.py {prompt_file} {repo_dir}" --tasks tests/fixtures/tasks
agentdoctor eval --agent codex --tasks .agentdoctor/tasks
```

Automatic evals run in isolated copies/worktrees and hide `.agentdoctor/hidden/**` until
after the agent has produced a patch. The Codex adapter fails clearly when the `codex`
binary is unavailable.

## task

```bash
agentdoctor task list
agentdoctor task show example_task
agentdoctor task validate --tasks .agentdoctor/tasks
agentdoctor task suggest
agentdoctor task scaffold --title "Add coverage for parser edge cases"
agentdoctor task checkout example_task
agentdoctor task grade example_task --diff HEAD~1..HEAD
```

Use these commands to create, validate, inspect, and manually grade eval tasks.

## optimize

```bash
agentdoctor optimize --agent command --agent-command "python tests/fixtures/fake_agent.py {prompt_file} {repo_dir}" --tasks tests/fixtures/tasks
agentdoctor optimize --agent manual --tasks .agentdoctor/tasks --apply
```

Runs a baseline eval, classifies failures, proposes deterministic instruction snippets,
evaluates candidates, and writes before/after artifacts.

## report

```bash
agentdoctor report --html --output .agentdoctor/reports/dashboard.html
agentdoctor report --markdown
agentdoctor report --json
agentdoctor report --compare run_a run_b
```

Builds static local reports from scan, risk, eval, and optimization artifacts.

## doctor

```bash
agentdoctor doctor
```

Validates AgentDoctor configuration and prints the loaded defaults or `agentdoctor.yml`.
