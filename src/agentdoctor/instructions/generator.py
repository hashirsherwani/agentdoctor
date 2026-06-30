"""Generate repository-specific agent instructions and AgentDoctor config."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml
from jinja2 import Environment, PackageLoader, select_autoescape

from agentdoctor.models import RepoScanResult
from agentdoctor.scan.test_detect import normalize_command_groups


@dataclass(frozen=True)
class GeneratedFile:
    path: Path
    content: str
    exists: bool
    will_write: bool


def _environment() -> Environment:
    return Environment(
        loader=PackageLoader("agentdoctor.instructions", "templates"),
        autoescape=select_autoescape(disabled_extensions=("md", "yml")),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def _project_name(root: Path) -> str:
    return root.name or "repository"


def _architecture_map(scan: RepoScanResult) -> list[str]:
    items: list[str] = []
    if scan.languages:
        items.append(f"Languages detected: {', '.join(scan.languages)}.")
    if scan.package_managers:
        items.append(f"Package managers: {', '.join(scan.package_managers)}.")
    if scan.frameworks:
        items.append(f"Frameworks/libraries detected: {', '.join(scan.frameworks)}.")
    if scan.ci_files:
        items.append(f"CI workflows: {', '.join(scan.ci_files)}.")
    if scan.public_api_paths:
        items.append(f"Public API entry points: {', '.join(scan.public_api_paths[:8])}.")
    if not items:
        items.append(
            "No strong language-specific structure was detected; follow existing files closely."
        )
    return items


def _context(scan: RepoScanResult, root: Path) -> dict[str, object]:
    project = _project_name(root)
    commands = normalize_command_groups(scan.commands, root, scan.languages)
    return {
        "project_name": project,
        "project_overview": (
            f"{project} is a {', '.join(scan.languages) if scan.languages else 'general'} "
            "repository scanned by AgentDoctor for local-first coding-agent guidance."
        ),
        "languages": scan.languages,
        "frameworks": scan.frameworks,
        "package_managers": scan.package_managers,
        "install_commands": commands.install,
        "test_commands": commands.test,
        "docs_commands": commands.docs,
        "benchmark_commands": commands.benchmark,
        "lint_commands": commands.lint,
        "typecheck_commands": commands.typecheck,
        "architecture_map": _architecture_map(scan),
        "generated_paths": scan.generated_paths or ["generated/**", "dist/**", "build/**"],
        "dangerous_paths": scan.dangerous_paths
        or [".github/workflows/**", "**/migrations/**", "infra/**"],
        "public_api_paths": scan.public_api_paths or ["src/**/api.py", "src/index.ts", "index.ts"],
        "readiness_score": scan.readiness_score,
        "findings": scan.findings,
    }


def _targets(scan: RepoScanResult, all_targets: bool, target: str | None) -> list[tuple[str, Path]]:
    requested = {"codex", "claude", "copilot", "config"} if target is None else set()
    if all_targets:
        requested.add("task")
    if target:
        requested.add("codex" if target == "agents" else target)

    templates: list[tuple[str, Path]] = []
    if "codex" in requested:
        templates.append(("AGENTS.md.j2", Path("AGENTS.md")))
    if "claude" in requested:
        templates.append(("CLAUDE.md.j2", Path("CLAUDE.md")))
    if "copilot" in requested:
        templates.append(("copilot-instructions.md.j2", Path(".github/copilot-instructions.md")))
        if scan.commands.test:
            templates.append(
                (
                    "path-specific.instructions.md.j2",
                    Path(".github/instructions/tests.instructions.md"),
                )
            )
        if "python" in scan.languages:
            templates.append(
                ("python.instructions.md.j2", Path(".github/instructions/python.instructions.md"))
            )
        if "typescript" in scan.languages or "javascript" in scan.languages:
            templates.append(
                (
                    "frontend.instructions.md.j2",
                    Path(".github/instructions/frontend.instructions.md"),
                )
            )
    if "config" in requested:
        templates.append(("agentdoctor.yml.j2", Path("agentdoctor.yml")))
    if "task" in requested:
        templates.append(("example_task.yml.j2", Path(".agentdoctor/tasks/example_task.yml")))
    return templates


def generate_instruction_files(
    scan: RepoScanResult,
    *,
    root: str | Path = ".",
    all_targets: bool = False,
    target: str | None = None,
    force: bool = False,
) -> list[GeneratedFile]:
    """Render instruction/config files without writing them."""

    if target and target not in {"agents", "codex", "claude", "copilot"}:
        msg = "target must be one of: agents, codex, claude, copilot"
        raise ValueError(msg)

    repo_root = Path(root).resolve()
    env = _environment()
    context = _context(scan, repo_root)
    generated: list[GeneratedFile] = []
    for template_name, relative_path in _targets(scan, all_targets, target):
        destination = repo_root / relative_path
        content = env.get_template(template_name).render(**context)
        if template_name == "agentdoctor.yml.j2":
            content = _normalize_yaml(content)
        exists = destination.exists()
        generated.append(
            GeneratedFile(
                path=relative_path,
                content=content,
                exists=exists,
                will_write=force or not exists,
            )
        )
    return generated


def _normalize_yaml(content: str) -> str:
    data = yaml.safe_load(content)
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=False)


def write_generated_files(root: str | Path, files: list[GeneratedFile]) -> list[GeneratedFile]:
    repo_root = Path(root).resolve()
    written: list[GeneratedFile] = []
    for generated in files:
        if not generated.will_write:
            continue
        destination = repo_root / generated.path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(generated.content, encoding="utf-8")
        written.append(generated)
    return written
