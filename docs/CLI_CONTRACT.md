# CLI Contract

All commands must support `--help`. All machine-readable output must be deterministic and parseable.

## agentdoctor scan

```bash
agentdoctor scan [--format text|json|markdown] [--json] [--output PATH] [--repo PATH]
```

Default format: text.

## agentdoctor init

```bash
agentdoctor init [--all] [--target codex|claude|copilot|agentdoctor] [--dry-run] [--force] [--repo PATH]
```

Default target: codex + agentdoctor config.

## agentdoctor risk

```bash
agentdoctor risk (--diff RANGE | --patch PATH) [--format text|json|markdown] [--output PATH] [--fail-on never|high|critical]
```

Default `fail-on`: never.

## agentdoctor eval

```bash
agentdoctor eval --agent manual|command|codex [--agent-command CMD] --tasks PATH [--split all|train|holdout] [--output PATH] [--timeout SECONDS] [--keep-worktrees]
```

## agentdoctor task

```bash
agentdoctor task list [--tasks PATH]
agentdoctor task show TASK_ID [--tasks PATH]
agentdoctor task checkout TASK_ID [--tasks PATH] [--output PATH]
agentdoctor task grade TASK_ID --diff RANGE [--tasks PATH]
```

## agentdoctor optimize

```bash
agentdoctor optimize --agent manual|command|codex --tasks PATH [--agent-command CMD] [--target AGENTS.md] [--output PATH] [--apply]
```

## agentdoctor report

```bash
agentdoctor report [--html|--markdown|--json] [--input PATH] [--output PATH] [--compare RUN_A RUN_B]
```

## agentdoctor doctor

```bash
agentdoctor doctor
```

Checks local environment, git availability, config validity, optional Codex availability, and test command detectability.


## Task authoring commands

```bash
agentdoctor task list
agentdoctor task show <task_id>
agentdoctor task validate --tasks .agentdoctor/tasks
agentdoctor task suggest
agentdoctor task scaffold --from-diff origin/main...HEAD
agentdoctor task scaffold --title "..."
agentdoctor task checkout <task_id>
agentdoctor task grade <task_id> --diff origin/main...HEAD
```

`task suggest` and `task scaffold` are intended to help maintainers create eval tasks and hidden/regression tests. Generated tasks are drafts; maintainers must review hidden tests for correctness.
