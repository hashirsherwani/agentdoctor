# GitHub Copilot Instructions For agentdoctor

Use these repository-specific rules when suggesting code.

## Commands

- Test: `pytest`
- Lint: `ruff check .`
- Typecheck: `mypy src`

## Coding Guidance

- Keep suggestions small and aligned with existing patterns.
- Add tests for behavior changes.
- Do not edit generated files directly.
- Do not change public APIs unless requested.
- Be conservative around CI, migrations, auth, security, billing, and infra.

## Generated Paths

- `generated/**`
- `dist/**`
- `build/**`

## Public API Paths

- `src/agentdoctor/__init__.py`
- `src/agentdoctor/instructions/__init__.py`
- `src/agentdoctor/scan/__init__.py`
