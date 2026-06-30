"""Command detection for tests, linting, typechecking, and setup."""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path
from typing import Any

import yaml

from agentdoctor.models import CommandSet
from agentdoctor.scan.ci_detect import WorkflowCommand, extract_workflow_command_records

BENCHMARK_TERMS = ("benchmark", "benchmarks", "codspeed", "perf", "performance")
GITHUB_EXPRESSION_RE = re.compile(r"\$\{\{[^}]+}}")
TOX_TEST_TERMS = ("py", "test", "tests", "pytest")
TOX_TYPECHECK_TERMS = ("mypy", "type", "typing", "pyright", "pyre")
TOX_DOCS_TERMS = ("docs", "doc", "sphinx", "mkdocs")
TOX_LINT_TERMS = ("lint", "ruff", "flake8", "black", "isort")
TOX_BENCHMARK_TERMS = ("bench", "benchmark", "codspeed", "perf", "performance")
PREFERRED_TEST_WORKFLOWS = {
    "test.yml",
    "test.yaml",
    "tests.yml",
    "tests.yaml",
    "ci.yml",
    "ci.yaml",
    "checks.yml",
    "checks.yaml",
}
BENCHMARK_WORKFLOWS = {
    "benchmark.yml",
    "benchmark.yaml",
    "benchmarks.yml",
    "benchmarks.yaml",
    "performance.yml",
    "performance.yaml",
    "perf.yml",
    "perf.yaml",
}


def _add_unique(commands: list[str], command: str) -> None:
    normalized = command.strip()
    if normalized and normalized not in commands:
        commands.append(normalized)


def _is_benchmark_command(command: str) -> bool:
    lower = command.lower()
    return any(term in lower for term in BENCHMARK_TERMS)


def _has_github_expression(command: str) -> bool:
    return bool(GITHUB_EXPRESSION_RE.search(command))


def _command_tokens(command: str) -> list[str]:
    try:
        return shlex.split(command)
    except ValueError:
        return command.split()


def _tox_envs(command: str) -> list[str]:
    tokens = _command_tokens(command)
    if "tox" not in tokens:
        return []
    tox_index = tokens.index("tox")
    args = tokens[tox_index + 1 :]
    envs: list[str] = []
    index = 0
    while index < len(args):
        token = args[index]
        if token in {"-e", "--env", "--envlist"} and index + 1 < len(args):
            envs.extend(part.strip() for part in args[index + 1].split(",") if part.strip())
            index += 2
            continue
        if token.startswith("-e") and len(token) > 2:
            envs.extend(part.strip() for part in token[2:].split(",") if part.strip())
        elif token.startswith(("--env=", "--envlist=")):
            envs.extend(part.strip() for part in token.split("=", 1)[1].split(",") if part.strip())
        index += 1
    return envs


def _env_contains(env: str, terms: tuple[str, ...]) -> bool:
    lower = env.lower()
    return any(term in lower for term in terms)


def _classify_tox_command(command: str) -> str | None:
    envs = _tox_envs(command)
    if not envs:
        return "test" if "tox" in _command_tokens(command) else None
    if any(_env_contains(env, TOX_BENCHMARK_TERMS) for env in envs):
        return "benchmark"
    if any(_env_contains(env, TOX_TYPECHECK_TERMS) for env in envs):
        return "typecheck"
    if any(_env_contains(env, TOX_DOCS_TERMS) for env in envs):
        return "docs"
    if any(_env_contains(env, TOX_LINT_TERMS) for env in envs):
        return "lint"
    if any(_env_contains(env, TOX_TEST_TERMS) for env in envs):
        return "test"
    return "test"


def _normalize_command(command: str) -> str:
    tokens = _command_tokens(command)
    if "tox" in tokens:
        envs = _tox_envs(command)
        if envs and (_has_github_expression(command) or tokens.index("tox") > 0):
            return f"tox -e {','.join(envs)}"
    return command


def _classify_command(command: str) -> str | None:
    normalized = _normalize_command(command)
    lower = normalized.lower()
    tox_kind = _classify_tox_command(normalized)
    if tox_kind:
        return tox_kind
    if any(term in lower for term in TOX_BENCHMARK_TERMS):
        return "benchmark"
    if any(
        token in lower
        for token in ("mypy", "pyright", "pyre", "tsc", "typecheck", "make types")
    ):
        return "typecheck"
    if any(
        token in lower
        for token in ("sphinx", "mkdocs", "npm run docs", "pnpm docs", "yarn docs", "make docs")
    ):
        return "docs"
    if any(
        token in lower
        for token in (
            "ruff",
            "eslint",
            "flake8",
            "black",
            "isort",
            "npm run lint",
            "pnpm lint",
            "make lint",
        )
    ):
        return "lint"
    if any(
        token in lower
        for token in ("pytest", "npm test", "pnpm test", "yarn test", "make test", "nox")
    ):
        return "test"
    return None


def _add_classified(commands: CommandSet, command: str, *, allow_test: bool = True) -> None:
    normalized = _normalize_command(command)
    kind = _classify_command(normalized)
    if kind == "test" and allow_test:
        _add_unique(commands.test, normalized)
    elif kind in {"docs", "benchmark", "lint", "typecheck"}:
        _add_unique(getattr(commands, kind), normalized)


def _workflow_rank(workflow: str) -> int:
    filename = Path(workflow).name.lower()
    if filename in PREFERRED_TEST_WORKFLOWS:
        return 0
    if filename in BENCHMARK_WORKFLOWS or any(term in filename for term in BENCHMARK_TERMS):
        return 20
    return 10


def _sort_workflow_records(records: list[WorkflowCommand]) -> list[tuple[int, WorkflowCommand]]:
    return sorted(enumerate(records), key=lambda item: (_workflow_rank(item[1].workflow), item[0]))


def _promote_python_primary_tests(commands: CommandSet, root: Path) -> None:
    preferred: list[str] = []
    if (root / "tox.ini").exists():
        preferred.append("tox")
    if (root / "tests").exists():
        preferred.append("pytest tests")
    preferred.append("pytest")

    for command in reversed(preferred):
        if command not in commands.test:
            commands.test.insert(0, command)


def _test_command_rank(command: str) -> tuple[int, int, str]:
    normalized = _normalize_command(command)
    lower = normalized.lower()
    clean_penalty = 20 if _has_github_expression(command) else 0
    clean_penalty += 10 if lower.startswith(("uvx ", "python -m tox", "python -m pytest")) else 0
    preferred = {
        "tox": 0,
        "tox -e py": 1,
        "pytest": 2,
        "pytest tests": 3,
    }
    if lower in preferred:
        return (clean_penalty, preferred[lower], lower)
    if lower.startswith("tox -e py"):
        return (clean_penalty, 4, lower)
    if lower.startswith("pytest"):
        return (clean_penalty, 5, lower)
    return (clean_penalty, 10, lower)


def _organize_detected_commands(commands: CommandSet, root: Path, languages: list[str]) -> None:
    for field in ("test", "docs", "benchmark", "lint", "typecheck"):
        values = list(getattr(commands, field))
        setattr(commands, field, [])
        for command in values:
            _add_classified(commands, command, allow_test=field == "test")

    benchmarks = [command for command in commands.test if _is_benchmark_command(command)]
    for command in benchmarks:
        _add_unique(commands.benchmark, command)
    primary = [command for command in commands.test if not _is_benchmark_command(command)]

    if "python" in languages and not primary and benchmarks:
        _promote_python_primary_tests(commands, root)
        primary = [command for command in commands.test if not _is_benchmark_command(command)]

    commands.test = []
    for command in sorted(primary, key=_test_command_rank):
        _add_unique(commands.test, command)


def normalize_command_groups(
    commands: CommandSet,
    root: str | Path = ".",
    languages: list[str] | None = None,
) -> CommandSet:
    """Return commands with lint/typecheck/docs/benchmark categories reclassified."""

    normalized = CommandSet(
        install=list(commands.install),
        test=list(commands.test),
        docs=list(commands.docs),
        benchmark=list(commands.benchmark),
        lint=list(commands.lint),
        typecheck=list(commands.typecheck),
    )
    _organize_detected_commands(normalized, Path(root), languages or [])
    return normalized


def _read_package_json(root: Path) -> dict[str, Any]:
    package_path = root / "package.json"
    if not package_path.exists():
        return {}
    try:
        raw = json.loads(package_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _read_agentdoctor_commands(root: Path) -> CommandSet:
    config_path = root / "agentdoctor.yml"
    if not config_path.exists():
        return CommandSet()
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError, UnicodeDecodeError):
        return CommandSet()
    if not isinstance(raw, dict):
        return CommandSet()
    command_data = raw.get("commands", {})
    if not isinstance(command_data, dict):
        return CommandSet()

    commands = CommandSet()
    for field in ("install", "test", "docs", "benchmark", "lint", "typecheck"):
        values = command_data.get(field, [])
        if isinstance(values, list):
            for value in values:
                if isinstance(value, str):
                    _add_unique(getattr(commands, field), value)
    return commands


def _package_manager(root: Path) -> str:
    if (root / "pnpm-lock.yaml").exists():
        return "pnpm"
    if (root / "yarn.lock").exists():
        return "yarn"
    return "npm"


def _script_command(manager: str, script: str) -> str:
    if manager == "yarn":
        return f"yarn {script}"
    if manager == "pnpm":
        return f"pnpm {script}"
    return f"npm run {script}" if script != "test" else "npm test"


def detect_commands(root: Path, languages: list[str]) -> CommandSet:
    commands = _read_agentdoctor_commands(root)
    package = _read_package_json(root)
    scripts = package.get("scripts") if isinstance(package.get("scripts"), dict) else {}
    manager = _package_manager(root)

    if (root / "pyproject.toml").exists():
        _add_unique(commands.install, "pip install -e '.[dev]'")
    elif (root / "requirements.txt").exists():
        _add_unique(commands.install, "pip install -r requirements.txt")
    if package:
        install = {"pnpm": "pnpm install", "yarn": "yarn install", "npm": "npm install"}[manager]
        _add_unique(commands.install, install)

    for _, record in _sort_workflow_records(extract_workflow_command_records(root)):
        command = record.command
        if _is_benchmark_command(command) or _workflow_rank(record.workflow) >= 20:
            _add_classified(commands, command, allow_test=False)
            continue
        _add_classified(commands, command)

    if scripts:
        for name in ("test", "test:unit", "test:ci"):
            if name in scripts:
                _add_unique(commands.test, _script_command(manager, name))
        for name in ("lint", "eslint"):
            if name in scripts:
                _add_unique(commands.lint, _script_command(manager, name))
        for name in ("typecheck", "type-check", "types"):
            if name in scripts:
                _add_unique(commands.typecheck, _script_command(manager, name))

    if (root / "tox.ini").exists():
        _add_unique(commands.test, "tox")
    if (root / "noxfile.py").exists():
        _add_unique(commands.test, "nox")
    if (root / "Makefile").exists():
        makefile = (root / "Makefile").read_text(encoding="utf-8", errors="ignore")
        if "\ntest:" in f"\n{makefile}":
            _add_unique(commands.test, "make test")
        if "\nlint:" in f"\n{makefile}":
            _add_unique(commands.lint, "make lint")
        if "\ntypecheck:" in f"\n{makefile}":
            _add_unique(commands.typecheck, "make typecheck")

    if "python" in languages:
        if not commands.test:
            _add_unique(commands.test, "pytest")
        pyproject = root / "pyproject.toml"
        pyproject_text = (
            pyproject.read_text(encoding="utf-8", errors="ignore") if pyproject.exists() else ""
        )
        if not commands.lint and ("ruff" in pyproject_text or (root / "ruff.toml").exists()):
            _add_unique(commands.lint, "ruff check .")
        if not commands.typecheck and ("mypy" in pyproject_text or (root / "mypy.ini").exists()):
            _add_unique(commands.typecheck, "mypy src")

    if "typescript" in languages or "javascript" in languages:
        if not commands.test and package:
            default_tests = {"pnpm": "pnpm test", "yarn": "yarn test", "npm": "npm test"}
            _add_unique(commands.test, default_tests[manager])
        if not commands.lint and (
            (root / "eslint.config.js").exists()
            or (root / "eslint.config.mjs").exists()
            or (root / "eslint.config.cjs").exists()
            or any(root.glob(".eslintrc*"))
        ):
            _add_unique(commands.lint, _script_command(manager, "lint"))
        if not commands.typecheck and (root / "tsconfig.json").exists():
            _add_unique(commands.typecheck, "tsc --noEmit")

    return normalize_command_groups(commands, root, languages)
