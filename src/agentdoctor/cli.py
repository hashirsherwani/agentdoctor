"""Typer command surface for AgentDoctor."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from agentdoctor import __version__
from agentdoctor.config import load_config
from agentdoctor.diff.parser import list_untracked_files, parse_git_diff, read_patch_file
from agentdoctor.eval.grader import grade_task
from agentdoctor.eval.runner import render_eval_markdown, render_task, run_eval
from agentdoctor.eval.task_scaffold import scaffold_task
from agentdoctor.eval.task_schema import find_task, load_tasks
from agentdoctor.eval.task_suggest import render_suggestions, suggest_tasks
from agentdoctor.eval.task_validate import validate_tasks
from agentdoctor.eval.test_runner import run_commands
from agentdoctor.instructions.generator import generate_instruction_files, write_generated_files
from agentdoctor.models import RepoScanResult
from agentdoctor.optimize import optimize_instructions, render_optimization_markdown
from agentdoctor.report.collector import collect_report_bundle, load_eval_summary
from agentdoctor.report.html import render_html_compare, render_html_dashboard
from agentdoctor.report.json import render_json_compare, render_json_report
from agentdoctor.report.markdown import render_markdown_compare, render_markdown_report
from agentdoctor.risk.report import render_risk_report
from agentdoctor.risk.scorer import (
    score_changed_files,
    score_diff_range_with_config,
    score_patch_file_with_config,
)
from agentdoctor.scan import scan_repository

app = typer.Typer(
    help="Local-first reliability checks for AI coding agents.",
    no_args_is_help=True,
)
task_app = typer.Typer(help="Manual eval task workflow commands.", no_args_is_help=True)
app.add_typer(task_app, name="task")

console = Console()
UNTRACKED_DIFF_WARNING = (
    "Untracked files are not included in this diff. "
    "Use --include-untracked or git add -N <file>."
)


def _git_diff_text(diff_range: str, root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "diff", "--binary", diff_range],
            cwd=root,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )
    except FileNotFoundError as exc:
        msg = "git executable was not found; use --patch or install git to grade --diff ranges"
        raise ValueError(msg) from exc
    if result.returncode != 0:
        msg = (result.stderr or "").strip() or f"git diff failed for range {diff_range!r}"
        raise ValueError(msg)
    return result.stdout or ""


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"agentdoctor {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option("--version", callback=_version_callback, help="Show AgentDoctor version."),
    ] = False,
) -> None:
    """Run AgentDoctor commands."""


def _scan_payload(result: RepoScanResult) -> dict[str, object]:
    payload = result.model_dump(mode="json")
    payload["test_commands"] = result.commands.test
    payload["docs_commands"] = result.commands.docs
    payload["benchmark_commands"] = result.commands.benchmark
    payload["lint_commands"] = result.commands.lint
    payload["typecheck_commands"] = result.commands.typecheck
    return payload


def _render_scan_markdown(result: RepoScanResult) -> str:
    package_managers = (
        ", ".join(result.package_managers) if result.package_managers else "none detected"
    )
    lines = [
        "# AgentDoctor Scan Report",
        "",
        f"- Root: `{result.root}`",
        f"- Readiness score: **{result.readiness_score}/100**",
        f"- Languages: {', '.join(result.languages) if result.languages else 'none detected'}",
        f"- Package managers: {package_managers}",
        "",
        "## Commands",
        "",
    ]
    for label, commands in (
        ("Install", result.commands.install),
        ("Test", result.commands.test),
        ("Docs", result.commands.docs),
        ("Benchmark", result.commands.benchmark),
        ("Lint", result.commands.lint),
        ("Typecheck", result.commands.typecheck),
    ):
        lines.append(f"### {label}")
        if commands:
            lines.extend(f"- `{command}`" for command in commands)
        else:
            lines.append("- Not detected")
        lines.append("")

    lines.extend(["## Repository Facts", ""])
    for label, values in (
        ("CI files", result.ci_files),
        ("Instruction files", result.existing_instruction_files),
        ("Generated paths", result.generated_paths),
        ("Public API paths", result.public_api_paths),
        ("Dangerous paths", result.dangerous_paths),
    ):
        lines.append(f"### {label}")
        if values:
            lines.extend(f"- `{value}`" for value in values)
        else:
            lines.append("- None detected")
        lines.append("")

    lines.extend(["## Findings", ""])
    if result.findings:
        for finding in result.findings:
            lines.append(f"- **{finding.severity}** `{finding.code}`: {finding.message}")
            if finding.recommendation:
                lines.append(f"  Recommendation: {finding.recommendation}")
    else:
        lines.append("- No findings.")
    return "\n".join(lines) + "\n"


def _render_scan_text(result: RepoScanResult) -> str:
    table = Table(title="AgentDoctor scan")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("Readiness", f"{result.readiness_score}/100")
    table.add_row("Languages", ", ".join(result.languages) or "none detected")
    table.add_row("Package managers", ", ".join(result.package_managers) or "none detected")
    table.add_row("Tests", "\n".join(result.commands.test) or "not detected")
    table.add_row("Docs", "\n".join(result.commands.docs) or "not detected")
    table.add_row("Benchmarks", "\n".join(result.commands.benchmark) or "not detected")
    table.add_row("Lint", "\n".join(result.commands.lint) or "not detected")
    table.add_row("Typecheck", "\n".join(result.commands.typecheck) or "not detected")
    table.add_row("CI", "\n".join(result.ci_files) or "not detected")
    with console.capture() as capture:
        console.print(table)
        if result.findings:
            console.print("\n[bold]Findings[/bold]")
            for finding in result.findings:
                console.print(f"- [{finding.severity}] {finding.message}")
    return capture.get()


def _write_or_print(content: str, output: Path | None) -> None:
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(content, encoding="utf-8")
    else:
        typer.echo(content, nl=False)


@app.command()
def scan(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
    format_: Annotated[
        str,
        typer.Option("--format", help="Output format: text, markdown, or json."),
    ] = "text",
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write output to a file."),
    ] = None,
) -> None:
    """Scan the repository for AI-agent readiness."""

    result = scan_repository(Path.cwd())
    selected_format = "json" if json_output else format_.lower()
    if selected_format == "json":
        content = json.dumps(_scan_payload(result), indent=2)
        if output:
            _write_or_print(content + "\n", output)
        else:
            typer.echo(content)
    elif selected_format == "markdown":
        _write_or_print(_render_scan_markdown(result), output)
    elif selected_format == "text":
        _write_or_print(_render_scan_text(result), output)
    else:
        console.print("[red]Unsupported scan format. Use text, markdown, or json.[/red]")
        raise typer.Exit(code=2)


@app.command()
def init(
    all_targets: Annotated[
        bool,
        typer.Option("--all", help="Generate all instruction targets."),
    ] = False,
    target: Annotated[
        str | None,
        typer.Option("--target", help="Instruction target: agents, codex, claude, or copilot."),
    ] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Print planned files only.")] = False,
    force: Annotated[
        bool,
        typer.Option("--force", help="Overwrite existing generated files."),
    ] = False,
) -> None:
    """Generate repository instructions and AgentDoctor config."""

    try:
        scan_result = scan_repository(Path.cwd())
        generated = generate_instruction_files(
            scan_result,
            root=Path.cwd(),
            all_targets=all_targets,
            target=target,
            force=force,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc

    if dry_run:
        console.print("[bold]AgentDoctor init dry run[/bold]")
        for item in generated:
            if item.will_write and item.exists:
                action = "overwrite"
            elif item.will_write:
                action = "write"
            else:
                action = "skip existing"
            console.print(f"\n[cyan]{item.path.as_posix()}[/cyan] ({action})")
            preview = item.content[:900].rstrip()
            typer.echo(preview)
        return

    written = write_generated_files(Path.cwd(), generated)
    skipped = [item for item in generated if not item.will_write]
    for item in written:
        if item.exists:
            console.print(f"[yellow]overwrote[/yellow] {item.path.as_posix()}")
        else:
            console.print(f"[green]wrote[/green] {item.path.as_posix()}")
    for item in skipped:
        console.print(f"[yellow]skipped existing[/yellow] {item.path.as_posix()} (use --force)")
    if not written and skipped:
        console.print("No files changed. Use --force to overwrite existing generated files.")


@app.command()
def risk(
    diff: Annotated[str | None, typer.Option("--diff", help="Git diff range to score.")] = None,
    patch: Annotated[Path | None, typer.Option("--patch", help="Patch file to score.")] = None,
    include_untracked: Annotated[
        bool,
        typer.Option(
            "--include-untracked",
            help="Include untracked files from git status as added files for --diff scoring.",
        ),
    ] = False,
    format_: Annotated[
        str,
        typer.Option("--format", help="Output format: text, markdown, github, or json."),
    ] = "text",
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write output to a file."),
    ] = None,
    fail_on: Annotated[
        str,
        typer.Option("--fail-on", help="Exit nonzero at threshold: never, high, or critical."),
    ] = "never",
    config_path: Annotated[
        Path,
        typer.Option("--config-path", help="AgentDoctor config path relative to the repo root."),
    ] = Path("agentdoctor.yml"),
) -> None:
    """Score patch risk and produce review guidance."""

    if bool(diff) == bool(patch):
        console.print("[red]Provide exactly one of --diff or --patch.[/red]")
        raise typer.Exit(code=2)
    selected_fail_on = fail_on.lower()
    if selected_fail_on not in {"never", "high", "critical"}:
        console.print("[red]Unsupported fail-on threshold. Use never, high, or critical.[/red]")
        raise typer.Exit(code=2)

    try:
        if diff:
            report = score_diff_range_with_config(
                diff,
                Path.cwd(),
                config_path,
                include_untracked=include_untracked,
            )
            if not include_untracked:
                diff_paths = {file.path.replace("\\", "/") for file in report.changed_files}
                untracked_outside_diff = [
                    path
                    for path in list_untracked_files(Path.cwd())
                    if path.replace("\\", "/") not in diff_paths
                ]
                if untracked_outside_diff:
                    typer.echo(f"warning {UNTRACKED_DIFF_WARNING}", err=True)
        else:
            if include_untracked:
                console.print("[red]--include-untracked can only be used with --diff.[/red]")
                raise typer.Exit(code=2)
            assert patch is not None
            report = score_patch_file_with_config(patch, Path.cwd(), config_path)
        content = render_risk_report(report, format_)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc

    _write_or_print(content, output)

    threshold_reached = (
        selected_fail_on == "critical"
        and report.level == "critical"
        or selected_fail_on == "high"
        and report.level in {"high", "critical"}
    )
    if threshold_reached:
        raise typer.Exit(code=1)


@app.command()
def eval(
    agent: Annotated[
        str,
        typer.Option("--agent", help="Agent adapter: manual, command, or codex."),
    ] = "manual",
    tasks: Annotated[Path, typer.Option("--tasks", help="Task YAML file or directory.")] = Path(
        ".agentdoctor/tasks"
    ),
    agent_command: Annotated[
        str | None,
        typer.Option("--agent-command", help="Command template for command/codex adapters."),
    ] = None,
    split: Annotated[
        str,
        typer.Option("--split", help="Task split: train, holdout, or all."),
    ] = "all",
    output: Annotated[
        Path,
        typer.Option("--output", help="Directory for eval run artifacts."),
    ] = Path(".agentdoctor/runs/latest"),
    expose_hidden_tests: Annotated[
        bool,
        typer.Option(
            "--expose-hidden-tests",
            help="Debug only: expose .agentdoctor/hidden to the agent workspace.",
        ),
    ] = False,
) -> None:
    """Run coding-agent reliability evals."""

    try:
        summary = run_eval(
            root=Path.cwd(),
            tasks_path=tasks,
            agent=agent,
            agent_command=agent_command,
            split=split,
            output=output,
            expose_hidden_tests=expose_hidden_tests,
        )
    except (ValueError, RuntimeError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc
    console.print(render_eval_markdown(summary))


@app.command()
def optimize(
    agent: Annotated[
        str,
        typer.Option("--agent", help="Agent adapter: manual, command, or codex."),
    ] = "manual",
    tasks: Annotated[Path, typer.Option("--tasks", help="Task YAML file or directory.")] = Path(
        ".agentdoctor/tasks"
    ),
    agent_command: Annotated[
        str | None,
        typer.Option("--agent-command", help="Command template for command/codex adapters."),
    ] = None,
    target: Annotated[Path, typer.Option("--target", help="Instruction file to optimize.")] = Path(
        "AGENTS.md"
    ),
    output: Annotated[
        Path,
        typer.Option("--output", help="Directory for optimization artifacts."),
    ] = Path(".agentdoctor/optimization/latest"),
    apply: Annotated[
        bool,
        typer.Option("--apply", help="Apply accepted instruction changes."),
    ] = False,
    split: Annotated[
        str,
        typer.Option(
            "--split",
            help="Task split for optimizer evaluation: train, holdout, or all.",
        ),
    ] = "train",
    expose_hidden_tests: Annotated[
        bool,
        typer.Option(
            "--expose-hidden-tests",
            help="Debug only: expose .agentdoctor/hidden to agent workspaces.",
        ),
    ] = False,
) -> None:
    """Optimize AGENTS.md using eval evidence."""

    try:
        report = optimize_instructions(
            root=Path.cwd(),
            tasks_path=tasks,
            agent=agent,
            agent_command=agent_command,
            target=target,
            output=output,
            apply=apply,
            split=split,
            expose_hidden_tests=expose_hidden_tests,
        )
    except (ValueError, RuntimeError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc
    console.print(render_optimization_markdown(report))


@app.command()
def report(
    html: Annotated[bool, typer.Option("--html", help="Write a static HTML dashboard.")] = False,
    markdown: Annotated[bool, typer.Option("--markdown", help="Write a Markdown report.")] = False,
    json_output: Annotated[bool, typer.Option("--json", help="Write a JSON report.")] = False,
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Output file path.")] = None,
    compare: Annotated[
        list[str] | None,
        typer.Option("--compare", help="Compare two run directories."),
    ] = None,
) -> None:
    """Generate local reports from AgentDoctor artifacts."""

    selected_formats = sum(1 for enabled in (html, markdown, json_output) if enabled)
    if selected_formats > 1:
        console.print("[red]Choose only one of --html, --markdown, or --json.[/red]")
        raise typer.Exit(code=2)

    selected_format = "html" if html else "json" if json_output else "markdown"
    if compare:
        if len(compare) != 2:
            console.print(
                "[red]--compare requires exactly two run directories or summary JSON files.[/red]"
            )
            raise typer.Exit(code=2)
        try:
            before = load_eval_summary(compare[0])
            after = load_eval_summary(compare[1])
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=2) from exc
        if selected_format == "html":
            content = render_html_compare(before, after)
        elif selected_format == "json":
            content = render_json_compare(before, after)
        else:
            content = render_markdown_compare(before, after)
        if selected_format == "html" and output is None:
            output = Path(".agentdoctor/reports/compare.html")
        _write_or_print(content, output)
        if output:
            console.print(f"[green]wrote[/green] {output}")
        return

    bundle = collect_report_bundle(Path.cwd())
    if selected_format == "html":
        content = render_html_dashboard(bundle)
        if output is None:
            output = Path(".agentdoctor/reports/dashboard.html")
    elif selected_format == "json":
        content = render_json_report(bundle)
    else:
        content = render_markdown_report(bundle)
    _write_or_print(content, output)
    if output:
        console.print(f"[green]wrote[/green] {output}")


@app.command()
def doctor(
    config: Annotated[Path, typer.Option("--config", help="Config file to validate.")] = Path(
        "agentdoctor.yml"
    ),
) -> None:
    """Validate AgentDoctor configuration and environment basics."""

    loaded = load_config(config)
    table = Table(title="AgentDoctor configuration")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("version", str(loaded.version))
    table.add_row("config", loaded.source_path or "defaults")
    table.add_row("fail_on", loaded.risk.fail_on)
    table.add_row("tasks_dir", loaded.eval.tasks_dir)
    console.print(table)


@task_app.command("list")
def task_list(
    tasks: Annotated[Path, typer.Option("--tasks", help="Task YAML file or directory.")] = Path(
        ".agentdoctor/tasks"
    ),
) -> None:
    """List configured eval tasks."""

    try:
        loaded = load_tasks(tasks)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc
    if not loaded:
        console.print(f"No eval tasks found in {tasks}.")
        return
    table = Table(title="AgentDoctor eval tasks")
    table.add_column("ID")
    table.add_column("Title")
    table.add_column("Type")
    table.add_column("Split")
    for task in loaded:
        table.add_row(task.id, task.title, str(task.type), str(task.split))
    console.print(table)


@task_app.command("show")
def task_show(
    task_id: Annotated[str, typer.Argument(help="Task id to show.")],
    tasks: Annotated[Path, typer.Option("--tasks", help="Task YAML file or directory.")] = Path(
        ".agentdoctor/tasks"
    ),
) -> None:
    """Show an eval task prompt and constraints."""

    try:
        task = find_task(tasks, task_id)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc
    typer.echo(render_task(task))


@task_app.command("checkout")
def task_checkout(
    task_id: Annotated[str, typer.Argument(help="Task id to prepare.")],
    tasks: Annotated[Path, typer.Option("--tasks", help="Task YAML file or directory.")] = Path(
        ".agentdoctor/tasks"
    ),
) -> None:
    """Prepare a manual task workflow."""

    try:
        task = find_task(tasks, task_id)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc
    checkout_dir = Path(".agentdoctor") / "manual" / task.id
    checkout_dir.mkdir(parents=True, exist_ok=True)
    (checkout_dir / "prompt.txt").write_text(task.prompt, encoding="utf-8")
    console.print(f"[green]prepared[/green] {checkout_dir / 'prompt.txt'}")
    console.print("Run your agent in the active repo, then grade with:")
    console.print("For uncommitted agent patches:")
    console.print(f"agentdoctor task grade {task.id} --diff HEAD")
    console.print("For committed agent patches:")
    console.print(f"agentdoctor task grade {task.id} --diff HEAD~1..HEAD")


@task_app.command("grade")
def task_grade(
    task_id: Annotated[str, typer.Argument(help="Task id to grade.")],
    diff: Annotated[str | None, typer.Option("--diff", help="Git diff range to grade.")] = None,
    patch: Annotated[Path | None, typer.Option("--patch", help="Patch file to grade.")] = None,
    tasks: Annotated[Path, typer.Option("--tasks", help="Task YAML file or directory.")] = Path(
        ".agentdoctor/tasks"
    ),
) -> None:
    """Grade a manual task patch."""

    if bool(diff) == bool(patch):
        console.print("[red]Provide exactly one of --diff or --patch.[/red]")
        raise typer.Exit(code=2)
    try:
        task = find_task(tasks, task_id)
        config = load_config(Path.cwd() / "agentdoctor.yml")
        if patch:
            changed_files = read_patch_file(patch)
            patch_text = patch.read_text(encoding="utf-8")
        else:
            assert diff is not None
            patch_text = _git_diff_text(diff, Path.cwd())
            changed_files = parse_git_diff(diff, Path.cwd())
        risk_report = score_changed_files(changed_files, config.risk)
        visible = run_commands(
            task.visible_tests,
            Path.cwd(),
            timeout_seconds=task.timeout_seconds or config.eval.timeout_seconds,
        )
        hidden = run_commands(
            task.hidden_tests,
            Path.cwd(),
            timeout_seconds=task.timeout_seconds or config.eval.timeout_seconds,
        )
        result = grade_task(
            task,
            agent="manual",
            visible=visible,
            hidden=hidden,
            risk_report=risk_report,
            patch_text=patch_text,
        )
    except (ValueError, RuntimeError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc
    typer.echo(json.dumps(result.model_dump(mode="json"), indent=2))


@task_app.command("validate")
def task_validate(
    tasks: Annotated[Path, typer.Option("--tasks", help="Task YAML file or directory.")] = Path(
        ".agentdoctor/tasks"
    ),
    allow_missing: Annotated[
        bool,
        typer.Option("--allow-missing", help="Allow referenced test paths that do not exist yet."),
    ] = False,
) -> None:
    """Validate eval task YAML files and hidden-test hygiene."""

    report = validate_tasks(tasks, repo_root=Path.cwd(), allow_missing=allow_missing)
    for warning in report.warnings:
        console.print(f"[yellow]warning[/yellow] {warning}")
    for error in report.errors:
        console.print(f"[red]error[/red] {error}")
    if not report.ok:
        raise typer.Exit(code=1)
    console.print("[green]eval tasks valid[/green]")


@task_app.command("suggest")
def task_suggest() -> None:
    """Suggest deterministic eval tasks from local repo facts."""

    typer.echo(render_suggestions(suggest_tasks(Path.cwd())))


@task_app.command("scaffold")
def task_scaffold(
    title: Annotated[str | None, typer.Option("--title", help="Task title to scaffold.")] = None,
    from_diff: Annotated[
        str | None,
        typer.Option("--from-diff", help="Use a diff range as context for the task title."),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option("--output", help="Output YAML path."),
    ] = None,
    force: Annotated[bool, typer.Option("--force", help="Overwrite existing files.")] = False,
) -> None:
    """Write a valid draft task YAML file."""

    selected_title = title or (
        f"Review agent patch from {from_diff}" if from_diff else "Example agent reliability task"
    )
    try:
        path = scaffold_task(title=selected_title, output=output, repo_root=Path.cwd(), force=force)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc
    console.print(f"[green]wrote[/green] {path}")
