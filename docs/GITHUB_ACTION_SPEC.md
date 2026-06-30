# GitHub Action Specification

AgentDoctor must include a reusable GitHub Action and a copy/paste workflow.

## Action inputs

- `diff-range`: default `origin/${{ github.base_ref }}...HEAD`
- `fail-on`: `never|high|critical`, default `never`
- `format`: `markdown|github|json`, default `github`
- `config-path`: default `agentdoctor.yml`
- `output`: default `agentdoctor-risk.md`
- `comment`: `true|false`, default `true`

## Action behavior

1. Install/run AgentDoctor.
2. Score the PR diff with `fail-on` disabled so comments and artifacts are still produced.
3. Save a machine-readable JSON report and the requested human report.
4. Optionally create or update a PR comment.
5. Fail after reporting if the configured threshold is reached.

## Example workflow

See `github_action/example_workflow.yml`.

## PR comments

AgentDoctor core should generate Markdown comments. The workflow may use `actions/github-script` to post them.

Default is comment-only to avoid noisy blocking. Use `fail-on: high` or `fail-on: critical`
when the team is ready to block risky pull requests.
