# Eval Harness Specification

The eval harness is the proof engine for AgentDoctor.

## Core idea

A coding-agent task is not successful just because visible tests pass. A task is successful only when tests, hidden regressions, file constraints, and patch risk all pass configured thresholds.

## Task files

YAML files in `.agentdoctor/tasks/*.yml`.

Required fields:

- id
- title
- prompt
- type
- difficulty
- visible_tests
- success

Optional fields:

- hidden_tests
- expected_files
- allowed_files
- forbidden_files
- risk_expectations
- split
- timeout_seconds

## Isolation

Automatic evals must run in isolated worktrees or temp copies. Manual mode may grade the active working tree only when the user explicitly asks with `task grade`.

## Artifacts

Store under:

```text
.agentdoctor/runs/{timestamp}_{agent}/{task_id}/
```

Files:

- prompt.txt
- metadata.json
- agent_stdout.log
- agent_stderr.log
- diff.patch
- changed_files.txt
- visible_test.log
- hidden_test.log
- risk.json
- result.json

## Metrics

- visible pass rate
- hidden pass rate
- task success rate
- high-risk patch rate
- mean risk score
- mean files touched
- mean LOC changed
- failure taxonomy counts
- patch bloat

## Manual workflow

```bash
agentdoctor task list
agentdoctor task show timezone_bug
agentdoctor task checkout timezone_bug
# user runs Codex/Claude/Cursor manually
agentdoctor task grade timezone_bug --diff origin/main...HEAD
```

## Command workflow

```bash
agentdoctor eval --agent command --agent-command "my-agent --prompt-file {prompt_file}" --tasks .agentdoctor/tasks
```
