from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from agentdoctor.cli import app
from agentdoctor.config import load_config
from agentdoctor.instructions.generator import generate_instruction_files, write_generated_files
from agentdoctor.models import CommandSet, RepoScanResult
from agentdoctor.scan import scan_repository

CORE_INIT_FILES = {
    "AGENTS.md",
    "CLAUDE.md",
    ".github/copilot-instructions.md",
    "agentdoctor.yml",
}


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _existing_paths(root: Path, paths: set[str]) -> set[str]:
    return {path for path in paths if (root / path).exists()}


def _file_map(root: Path, commands: CommandSet) -> dict[str, str]:
    scan = RepoScanResult(
        root=str(root),
        languages=["python"],
        package_managers=["pip"],
        commands=commands,
        readiness_score=60,
    )
    return {
        generated.path.as_posix(): generated.content
        for generated in generate_instruction_files(scan, root=root, all_targets=True)
    }


def test_generate_instruction_files_are_repo_specific(tmp_path: Path) -> None:
    _write(tmp_path / "pyproject.toml", "[project]\nname='sample'\n[tool.ruff]\n")
    _write(tmp_path / "src/sample/api.py", "def hello():\n    return 'hi'\n")
    scan = scan_repository(tmp_path)

    files = generate_instruction_files(scan, root=tmp_path, all_targets=True)
    paths = {file.path.as_posix(): file for file in files}

    assert "AGENTS.md" in paths
    assert "CLAUDE.md" in paths
    assert ".github/copilot-instructions.md" in paths
    assert ".github/instructions/tests.instructions.md" in paths
    assert ".github/instructions/python.instructions.md" in paths
    assert "agentdoctor.yml" in paths
    assert ".agentdoctor/tasks/example_task.yml" in paths
    assert "{{" not in paths["AGENTS.md"].content
    assert "pytest" in paths["AGENTS.md"].content
    assert "Generated-File Policy" in paths["AGENTS.md"].content
    assert "Public API Policy" in paths["AGENTS.md"].content


def test_generated_config_preserves_typecheck_command_category(tmp_path: Path) -> None:
    files = _file_map(
        tmp_path,
        CommandSet(
            lint=["ruff check .", "tox -e mypy"],
            docs=["tox -e docs"],
            benchmark=["tox -e codspeed"],
        ),
    )

    config_path = tmp_path / "agentdoctor.yml"
    config_path.write_text(files["agentdoctor.yml"], encoding="utf-8")
    config = load_config(config_path)

    assert config.commands.lint == ["ruff check ."]
    assert config.commands.typecheck == ["tox -e mypy"]
    assert config.commands.docs == ["tox -e docs"]
    assert config.commands.benchmark == ["tox -e codspeed"]


def test_generated_instruction_files_use_same_classified_command_groups(tmp_path: Path) -> None:
    files = _file_map(
        tmp_path,
        CommandSet(
            lint=["ruff check .", "tox -e mypy"],
            docs=["tox -e docs"],
            benchmark=["tox -e perf"],
        ),
    )

    for path in ("AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md"):
        content = files[path]
        assert "Lint: `ruff check .`" in content or "- `ruff check .`" in content
        assert "Typecheck: `tox -e mypy`" in content or "- `tox -e mypy`" in content
        assert "Docs: `tox -e docs`" in content or "- `tox -e docs`" in content
        assert "benchmark/performance" in content
        assert "Lint: `tox -e mypy`" not in content


def test_scan_and_init_keep_tox_mypy_under_typecheck(tmp_path: Path) -> None:
    _write(tmp_path / "pyproject.toml", "[project]\nname='sample'\n[tool.ruff]\n")
    _write(tmp_path / "tox.ini", "[tox]\nenvlist = py,mypy\n")
    _write(
        tmp_path / ".github/workflows/ci.yml",
        "name: CI\n"
        "on: [push]\n"
        "jobs:\n"
        "  checks:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - run: ruff check .\n"
        "      - run: tox -e mypy\n",
    )

    scan = scan_repository(tmp_path)
    files = generate_instruction_files(scan, root=tmp_path)
    config_content = next(
        generated.content
        for generated in files
        if generated.path.as_posix() == "agentdoctor.yml"
    )
    (tmp_path / "agentdoctor.yml").write_text(config_content, encoding="utf-8")
    config = load_config(tmp_path / "agentdoctor.yml")

    assert scan.commands.lint == ["ruff check ."]
    assert scan.commands.typecheck == ["tox -e mypy"]
    assert config.commands.lint == ["ruff check ."]
    assert config.commands.typecheck == ["tox -e mypy"]


def test_write_generated_files_respects_existing_without_force(tmp_path: Path) -> None:
    _write(tmp_path / "pyproject.toml", "[project]\nname='sample'\n")
    _write(tmp_path / "AGENTS.md", "existing\n")
    scan = scan_repository(tmp_path)

    files = generate_instruction_files(scan, root=tmp_path, all_targets=True)
    write_generated_files(tmp_path, files)

    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "existing\n"
    assert (tmp_path / "CLAUDE.md").exists()
    assert (tmp_path / ".agentdoctor/tasks/example_task.yml").exists()


def test_default_init_writes_all_core_files(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _write(tmp_path / "README.md", "# Sample\n")
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    result = runner.invoke(app, ["init"])

    assert result.exit_code == 0
    assert _existing_paths(tmp_path, CORE_INIT_FILES) == CORE_INIT_FILES
    assert ".agentdoctor/tasks/example_task.yml" not in result.stdout
    for path in CORE_INIT_FILES:
        assert f"wrote {path}" in result.stdout


def test_init_dry_run_and_write_have_same_core_file_set(
    tmp_path: Path,
    monkeypatch,
) -> None:  # type: ignore[no-untyped-def]
    _write(tmp_path / "README.md", "# Sample\n")
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    dry_run = runner.invoke(app, ["init", "--dry-run"])
    write_run = runner.invoke(app, ["init"])

    assert dry_run.exit_code == 0
    assert write_run.exit_code == 0
    for path in CORE_INIT_FILES:
        assert path in dry_run.stdout
        assert f"wrote {path}" in write_run.stdout
    assert _existing_paths(tmp_path, CORE_INIT_FILES) == CORE_INIT_FILES


def test_init_skips_existing_files_without_force(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _write(tmp_path / "README.md", "# Sample\n")
    _write(tmp_path / "AGENTS.md", "existing guidance\n")
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    result = runner.invoke(app, ["init"])

    assert result.exit_code == 0
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "existing guidance\n"
    assert "skipped existing AGENTS.md" in result.stdout
    assert "wrote CLAUDE.md" in result.stdout


def test_init_force_overwrites_existing_files(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _write(tmp_path / "README.md", "# Sample\n")
    _write(tmp_path / "AGENTS.md", "existing guidance\n")
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    result = runner.invoke(app, ["init", "--force"])

    assert result.exit_code == 0
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") != "existing guidance\n"
    assert "overwrote AGENTS.md" in result.stdout


def test_init_target_agents_only_writes_agents_md(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _write(tmp_path / "README.md", "# Sample\n")
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    result = runner.invoke(app, ["init", "--target", "agents"])

    assert result.exit_code == 0
    assert (tmp_path / "AGENTS.md").exists()
    assert not (tmp_path / "CLAUDE.md").exists()
    assert not (tmp_path / ".github/copilot-instructions.md").exists()
    assert not (tmp_path / "agentdoctor.yml").exists()
    assert "wrote AGENTS.md" in result.stdout
    assert "CLAUDE.md" not in result.stdout


def test_init_cli_all_dry_run_and_write(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _write(
        tmp_path / "package.json",
        '{"scripts":{"test":"vitest run","typecheck":"tsc --noEmit"}}',
    )
    _write(tmp_path / "tsconfig.json", "{}\n")
    _write(tmp_path / "src/index.ts", "export const answer = 42;\n")
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    dry_run = runner.invoke(app, ["init", "--all", "--dry-run"])
    write_run = runner.invoke(app, ["init", "--all"])

    assert dry_run.exit_code == 0
    assert "AgentDoctor init dry run" in dry_run.stdout
    assert "AGENTS.md" in dry_run.stdout
    assert write_run.exit_code == 0
    assert (tmp_path / "AGENTS.md").exists()
    assert (tmp_path / "CLAUDE.md").exists()
    assert (tmp_path / ".github/copilot-instructions.md").exists()
    assert (tmp_path / ".github/instructions/frontend.instructions.md").exists()
    config = load_config(tmp_path / "agentdoctor.yml")
    assert config.repo.name == tmp_path.name
    assert config.commands.test == ["npm test"]
