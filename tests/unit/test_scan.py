from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from agentdoctor.cli import app
from agentdoctor.scan import scan_repository


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_scan_detects_python_repo(tmp_path: Path) -> None:
    _write(
        tmp_path / "pyproject.toml",
        """
[project]
name = "sample"
dependencies = ["pytest", "ruff", "mypy"]
[tool.ruff]
line-length = 100
[tool.mypy]
python_version = "3.11"
""",
    )
    _write(tmp_path / "src/sample/__init__.py", "__all__ = ['hello']\n")
    _write(tmp_path / "src/sample/api.py", "def hello() -> str:\n    return 'hi'\n")
    _write(tmp_path / "tests/test_sample.py", "def test_sample():\n    assert True\n")
    _write(
        tmp_path / ".github/workflows/ci.yml",
        "jobs:\n  test:\n    steps:\n      - run: pytest\n",
    )
    _write(tmp_path / "AGENTS.md", "# Instructions\n")

    result = scan_repository(tmp_path)

    assert "python" in result.languages
    assert "pip" in result.package_managers
    assert "pytest" in result.commands.test
    assert "ruff check ." in result.commands.lint
    assert "mypy src" in result.commands.typecheck
    assert "src/sample/__init__.py" in result.public_api_paths
    assert result.readiness_score > 50


def test_scan_detects_typescript_repo(tmp_path: Path) -> None:
    _write(
        tmp_path / "package.json",
        json.dumps(
            {
                "scripts": {
                    "test": "vitest run",
                    "lint": "eslint .",
                    "typecheck": "tsc --noEmit",
                },
                "dependencies": {"react": "^19.0.0"},
            }
        ),
    )
    _write(tmp_path / "tsconfig.json", "{}\n")
    _write(tmp_path / "src/index.ts", "export const answer = 42;\n")
    _write(tmp_path / "dist/index.js", "export const answer = 42;\n")

    result = scan_repository(tmp_path)

    assert "typescript" in result.languages
    assert "npm" in result.package_managers
    assert result.commands.test == ["npm test"]
    assert result.commands.lint == ["npm run lint"]
    assert result.commands.typecheck == ["npm run typecheck"]
    assert "react" in result.frameworks
    assert "src/index.ts" in result.public_api_paths
    assert "dist/index.js" in result.generated_paths


def test_scan_prefers_agentdoctor_config_commands(tmp_path: Path) -> None:
    _write(tmp_path / "pyproject.toml", "[project]\nname='sample'\n")
    _write(
        tmp_path / "agentdoctor.yml",
        """
version: 1
commands:
  install:
    - make setup
  test:
    - make test
  lint:
    - make lint
  typecheck:
    - make types
""",
    )
    _write(tmp_path / "src/sample/api.py", "def hello():\n    return 'hi'\n")

    result = scan_repository(tmp_path)

    assert result.commands.install == ["make setup", "pip install -e '.[dev]'"]
    assert result.commands.test == ["make test"]
    assert result.commands.lint == ["make lint"]
    assert result.commands.typecheck == ["make types"]


def test_scan_prefers_normal_tests_before_benchmark_workflows(tmp_path: Path) -> None:
    _write(tmp_path / "pyproject.toml", "[project]\nname='sample'\n")
    _write(tmp_path / "tests/test_sample.py", "def test_sample():\n    assert True\n")
    _write(
        tmp_path / ".github/workflows/benchmark.yml",
        """
jobs:
  benchmark:
    steps:
      - run: pytest tests/test_benchmarks.py --codspeed
""",
    )
    _write(
        tmp_path / ".github/workflows/tests.yml",
        """
jobs:
  test:
    steps:
      - run: tox
""",
    )

    result = scan_repository(tmp_path)

    assert result.commands.test[0] == "tox"
    assert "pytest tests/test_benchmarks.py --codspeed" not in result.commands.test
    assert result.commands.benchmark == ["pytest tests/test_benchmarks.py --codspeed"]


def test_scan_classifies_tox_docs_as_docs(tmp_path: Path) -> None:
    _write(tmp_path / "pyproject.toml", "[project]\nname='sample'\n")
    _write(tmp_path / "src/sample/api.py", "def hello():\n    return 'hi'\n")
    _write(
        tmp_path / ".github/workflows/docs.yml",
        """
jobs:
  docs:
    steps:
      - run: uvx --with tox-uv tox -e docs
""",
    )

    result = scan_repository(tmp_path)

    assert "tox -e docs" in result.commands.docs
    assert "tox -e docs" not in result.commands.test


def test_scan_classifies_tox_mypy_as_typecheck(tmp_path: Path) -> None:
    _write(tmp_path / "pyproject.toml", "[project]\nname='sample'\n")
    _write(tmp_path / "src/sample/api.py", "def hello():\n    return 'hi'\n")
    _write(
        tmp_path / ".github/workflows/ci.yml",
        """
jobs:
  typecheck:
    steps:
      - run: uvx --with tox-uv tox -e mypy
""",
    )

    result = scan_repository(tmp_path)

    assert "tox -e mypy" in result.commands.typecheck
    assert "tox -e mypy" not in result.commands.test


def test_scan_classifies_codspeed_as_benchmark(tmp_path: Path) -> None:
    _write(tmp_path / "pyproject.toml", "[project]\nname='sample'\n")
    _write(tmp_path / "src/sample/api.py", "def hello():\n    return 'hi'\n")
    _write(
        tmp_path / ".github/workflows/ci.yml",
        """
jobs:
  benchmark:
    steps:
      - run: pytest tests/test_benchmarks.py --codspeed
""",
    )

    result = scan_repository(tmp_path)

    assert result.commands.benchmark == ["pytest tests/test_benchmarks.py --codspeed"]
    assert "pytest tests/test_benchmarks.py --codspeed" not in result.commands.test


def test_scan_ranks_github_actions_matrix_command_after_clean_tox(tmp_path: Path) -> None:
    _write(tmp_path / "pyproject.toml", "[project]\nname='sample'\n")
    _write(tmp_path / "tox.ini", "[tox]\nenvlist = py\n")
    _write(tmp_path / "src/sample/api.py", "def hello():\n    return 'hi'\n")
    _write(
        tmp_path / ".github/workflows/tests.yml",
        """
jobs:
  test:
    steps:
      - run: uvx --python ${{ matrix.python-version }} --with tox-uv tox -e py
""",
    )

    result = scan_repository(tmp_path)

    assert result.commands.test[0] == "tox"
    assert result.commands.test[1] == "tox -e py"
    assert "uvx --python ${{ matrix.python-version }} --with tox-uv tox -e py" not in (
        result.commands.test
    )


def test_scan_detects_root_copilot_instruction_files(tmp_path: Path) -> None:
    _write(tmp_path / "package.json", '{"scripts":{"test":"vitest run"}}')
    _write(tmp_path / ".github/instructions/tests.instructions.md", "# Tests\n")

    result = scan_repository(tmp_path)

    assert ".github/instructions/tests.instructions.md" in result.existing_instruction_files


def test_scan_uses_eslint_config_as_lint_signal(tmp_path: Path) -> None:
    _write(tmp_path / "package.json", '{"scripts":{"test":"vitest run"}}')
    _write(tmp_path / "eslint.config.js", "export default [];\n")
    _write(tmp_path / "src/index.js", "export const answer = 42;\n")

    result = scan_repository(tmp_path)

    assert result.commands.lint == ["npm run lint"]


def test_scan_cli_json_and_markdown(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _write(tmp_path / "pyproject.toml", "[project]\nname='sample'\n")
    _write(tmp_path / "src/sample/api.py", "def hello():\n    return 'hi'\n")
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    json_result = runner.invoke(app, ["scan", "--json"])
    markdown_result = runner.invoke(app, ["scan", "--format", "markdown"])

    assert json_result.exit_code == 0
    payload = json.loads(json_result.stdout)
    assert payload["readiness_score"] >= 0
    assert payload["test_commands"] == ["pytest"]
    assert markdown_result.exit_code == 0
    assert "# AgentDoctor Scan Report" in markdown_result.stdout
