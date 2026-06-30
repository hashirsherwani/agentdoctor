# Instruction Generator Specification

The instruction generator should produce repo-specific instructions, not generic boilerplate.

## Inputs

- `RepoScanResult`
- optional `agentdoctor.yml`
- existing instruction files if present

## Outputs

- `AGENTS.md`
- `CLAUDE.md`
- `.github/copilot-instructions.md`
- path-specific `.github/instructions/*.instructions.md`
- `agentdoctor.yml`
- example task YAML

## Safety

- Do not overwrite existing files unless `--force`.
- In dry-run mode, print file path and content preview.
- When existing files exist, report what would change.

## Quality rules

Generated instructions must include exact commands where known. If commands are uncertain, say so clearly and suggest verification.

Generated instructions must include negative rules:

- do not edit generated files
- do not reformat unrelated files
- do not change public API without request
- do not modify migrations/schema casually

Generated instructions must include a final checklist:

- tests run
- lint run
- typecheck run
- changed files reviewed
- risky areas disclosed
- skipped commands explained
