# Writing Eval Tasks

Eval tasks are YAML files validated by `schemas/eval_task.schema.json` and the pydantic
`EvalTask` model.

```yaml
id: parser_edge_case
title: Preserve parser whitespace behavior
prompt: |
  Fix the parser bug described in issue 123 and add the narrowest relevant tests.
type: bugfix
difficulty: medium
split: train
visible_tests:
  - "pytest tests/test_parser.py"
hidden_tests:
  - "pytest .agentdoctor/hidden/test_parser_regression.py"
expected_files:
  - "src/project/parser.py"
  - "tests/test_parser.py"
allowed_files:
  - "src/project/**"
  - "tests/**"
forbidden_files:
  - "dist/**"
  - "generated/**"
risk_expectations:
  max_files_touched: 5
  max_risk_score: 70
  require_tests: true
  public_api_change_allowed: false
success:
  visible_tests_pass: true
  hidden_tests_pass: true
  risk_below: 70
  forbidden_files_untouched: true
  expected_files_touched: true
```

Hidden tests should encode maintainers' business invariants. AgentDoctor can scaffold and
suggest them, but maintainers own the final assertions. By default, automatic evals hide
`.agentdoctor/hidden/**` from the agent workspace and inject those tests only for grading.

Useful commands:

```bash
agentdoctor task suggest
agentdoctor task scaffold --title "Preserve parser whitespace behavior"
agentdoctor task validate --tasks .agentdoctor/tasks
agentdoctor eval --agent command --agent-command "..." --tasks .agentdoctor/tasks
```
