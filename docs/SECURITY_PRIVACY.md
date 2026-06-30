# Security and Privacy

AgentDoctor is local-first.

## Defaults

- No repo code is uploaded.
- No API calls are made by scan/init/risk.
- Eval runs only local commands configured by the user.
- External agent execution requires explicit adapter/command selection.

## Risks

Eval tasks execute shell commands. This is powerful and potentially dangerous. Treat tasks as trusted repo-owner config.

## Required safeguards

- Show commands before running in verbose mode.
- Use timeouts.
- Capture logs.
- Fail clearly on command errors.
- Do not leak environment variables into reports except command names and exit codes.
- Do not print secrets detected in output; redact common patterns when possible.

## Redaction patterns

Redact values matching common key names:

- `*_TOKEN`
- `*_KEY`
- `*_SECRET`
- `PASSWORD`
- `OPENAI_API_KEY`
- `ANTHROPIC_API_KEY`
- `GITHUB_TOKEN`
