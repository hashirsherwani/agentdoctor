# Scanner Specification

## Goals

The scanner extracts facts that make the rest of AgentDoctor useful. It should be robust, heuristic, and conservative.

## Walk strategy

- Ignore `.git`, `.venv`, `node_modules`, `dist`, `build`, `.agentdoctor/runs` by default.
- Limit file reads to known config/docs files and small text files.
- Avoid reading huge binary files.

## Detection priority

For commands:

1. Explicit `agentdoctor.yml`
2. GitHub Actions workflows
3. package manager scripts
4. pyproject/tox/nox/make
5. README commands
6. defaults

Detected commands are separated into test, docs, benchmark, lint, and typecheck buckets. Tox
environment names are classified by their purpose, so `tox -e docs` is treated as docs,
`tox -e mypy` as typecheck, and CodSpeed/performance commands as benchmarks. GitHub Actions
matrix commands may be normalized to runnable local tox commands and are ranked behind cleaner
local commands such as `tox`, `tox -e py`, and `pytest`.

## Python command defaults

If no commands detected:

- test: `pytest`
- lint: `ruff check .` if ruff config/package found
- typecheck: `mypy src` if mypy config/package found

## TypeScript command defaults

If no commands detected:

- test: `npm test` or `pnpm test` depending lockfile
- lint: `npm run lint` / `pnpm lint` if script exists
- typecheck: `npm run typecheck` / `pnpm typecheck` if script exists; else `tsc --noEmit` if tsconfig found

## Findings

Findings must include severity:

- info
- warning
- high

Examples:

- no agent instructions found
- no test command detected
- tests appear to require secrets/external services
- generated files not documented
- public API policy missing
- repo has multiple package roots
