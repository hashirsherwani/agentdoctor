# GitHub Action

AgentDoctor ships a composite action in `github_action/action.yml` and an example workflow
in `github_action/example_workflow.yml`.

## Copy/paste workflow

```yaml
name: AgentDoctor

on:
  pull_request:

jobs:
  risk:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: write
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

The default is comment-only. Set `fail-on: high` or `fail-on: critical` after the team is
comfortable with the score.

## Inputs

- `diff-range`: git range passed to `agentdoctor risk`.
- `fail-on`: `never`, `high`, or `critical`.
- `format`: `markdown`, `github`, or `json`.
- `config-path`: path to `agentdoctor.yml`.
- `comment`: whether to create or update a pull request comment.
- `output`: artifact path for the rendered report.
