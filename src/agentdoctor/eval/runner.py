"""High-level eval runner."""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from difflib import unified_diff
from pathlib import Path

from agentdoctor.agents import CodexAdapter, CommandAdapter, ManualAdapter
from agentdoctor.agents.base import BaseAgentAdapter
from agentdoctor.config import load_config
from agentdoctor.diff.parser import (
    filter_patch_text,
    is_ignored_artifact_path,
    parse_patch_text,
)
from agentdoctor.eval.grader import grade_task
from agentdoctor.eval.task_schema import load_tasks
from agentdoctor.eval.test_runner import TestRunResult, run_commands
from agentdoctor.eval.worktree import create_workspace, inject_hidden_tests
from agentdoctor.models import EvalResult, EvalRunSummary, EvalTask, RiskLevel
from agentdoctor.risk.report import render_risk_markdown
from agentdoctor.risk.scorer import score_changed_files


def _adapter_for(
    agent: str,
    agent_command: str | None,
    timeout_seconds: int,
) -> BaseAgentAdapter:
    selected = agent.lower()
    if selected == "manual":
        return ManualAdapter()
    if selected == "command":
        if not agent_command:
            msg = "--agent-command is required when --agent command is used"
            raise ValueError(msg)
        return CommandAdapter(agent_command, timeout_seconds=timeout_seconds)
    if selected == "codex":
        return CodexAdapter(agent_command, timeout_seconds=timeout_seconds)
    msg = "Unsupported agent. Use manual, command, or codex."
    raise ValueError(msg)


def _git_diff(repo_dir: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "diff", "--binary"],
            cwd=repo_dir,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        return ""
    if result.returncode != 0:
        return ""
    patch_text = result.stdout or ""
    if not patch_text.lstrip().startswith(("diff --git", "--- ")):
        return patch_text
    try:
        return filter_patch_text(patch_text)
    except ValueError:
        return patch_text


def _should_snapshot(path: Path, repo_dir: Path) -> bool:
    rel = path.relative_to(repo_dir)
    ignored_parts = {".git", "__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache"}
    if any(part in ignored_parts for part in rel.parts):
        return False
    if is_ignored_artifact_path(rel.as_posix()):
        return False
    return path.is_file()


def _snapshot(repo_dir: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in repo_dir.rglob("*"):
        if not _should_snapshot(path, repo_dir):
            continue
        rel = path.relative_to(repo_dir).as_posix()
        try:
            files[rel] = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
    return files


def _diff_from_snapshot(before: dict[str, str], repo_dir: Path) -> str:
    after = _snapshot(repo_dir)
    chunks: list[str] = []
    for rel in sorted(set(before) | set(after)):
        old = before.get(rel)
        new = after.get(rel)
        if old == new:
            continue
        old_lines = [] if old is None else old.splitlines()
        new_lines = [] if new is None else new.splitlines()
        from_file = "/dev/null" if old is None else f"a/{rel}"
        to_file = "/dev/null" if new is None else f"b/{rel}"
        chunks.extend(
            unified_diff(
                old_lines,
                new_lines,
                fromfile=from_file,
                tofile=to_file,
                lineterm="",
            )
        )
    if not chunks:
        return ""
    return "\n".join(chunks) + "\n"


def _changed_files(repo_dir: Path, patch_text: str) -> list[str]:
    parsed = parse_patch_text(patch_text) if patch_text.strip() else []
    if parsed:
        return [file.path for file in parsed]
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=repo_dir,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        return []
    if result.returncode != 0:
        return []
    return [
        path
        for line in (result.stdout or "").splitlines()
        if line.strip()
        for path in [line[3:].strip().replace("\\", "/")]
        if not is_ignored_artifact_path(path)
    ]


def _empty_tests() -> TestRunResult:
    return TestRunResult(runs=[])


def _write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def run_eval(
    *,
    root: str | Path,
    tasks_path: str | Path,
    agent: str = "manual",
    agent_command: str | None = None,
    split: str = "all",
    output: str | Path = ".agentdoctor/runs/latest",
    expose_hidden_tests: bool = False,
) -> EvalRunSummary:
    """Run eval tasks and write per-task artifacts."""

    repo_root = Path(root).resolve()
    config = load_config(repo_root / "agentdoctor.yml")
    tasks = load_tasks(tasks_path, split=split)
    timeout = config.eval.timeout_seconds
    adapter = _adapter_for(agent, agent_command, timeout)
    available, reason = adapter.available()
    if not available:
        raise RuntimeError(reason or f"{agent} adapter is unavailable")

    output_dir = Path(output)
    output_dir.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    results = []
    for task in tasks:
        task_run_dir = output_dir / task.id
        task_run_dir.mkdir(parents=True, exist_ok=True)
        (task_run_dir / "prompt.txt").write_text(task.prompt, encoding="utf-8")
        workspace = create_workspace(
            repo_root,
            task_run_dir,
            expose_hidden_tests=expose_hidden_tests,
        )
        before_snapshot = _snapshot(workspace.repo_dir)
        agent_result = adapter.run_task(task, workspace.repo_dir, task_run_dir)
        (task_run_dir / "agent_stdout.log").write_text(
            agent_result.stdout or "",
            encoding="utf-8",
        )
        (task_run_dir / "agent_stderr.log").write_text(
            agent_result.stderr or "",
            encoding="utf-8",
        )
        _write_json(task_run_dir / "agent_result.json", agent_result.to_dict())

        patch_text = _git_diff(workspace.repo_dir) or _diff_from_snapshot(
            before_snapshot,
            workspace.repo_dir,
        )
        (task_run_dir / "diff.patch").write_text(patch_text, encoding="utf-8")
        changed_files = _changed_files(workspace.repo_dir, patch_text)
        (task_run_dir / "changed_files.txt").write_text(
            "\n".join(changed_files) + ("\n" if changed_files else ""),
            encoding="utf-8",
        )

        if agent_result.unavailable:
            visible = _empty_tests()
            hidden = _empty_tests()
            risk_report = score_changed_files([], config.risk)
            _write_json(task_run_dir / "risk.json", risk_report.model_dump(mode="json"))
            (task_run_dir / "risk.md").write_text(
                render_risk_markdown(risk_report),
                encoding="utf-8",
            )
            result = EvalResult(
                task_id=task.id,
                agent=agent,
                visible_pass=False,
                hidden_pass=False,
                risk_score=0,
                risk_level=RiskLevel.low,
                files_touched=0,
                loc_changed=0,
                success=False,
                failure_modes=["manual_workflow_required"],
                artifacts_dir=str(task_run_dir),
            )
            (task_run_dir / "visible_test.log").write_text(visible.to_log(), encoding="utf-8")
            (task_run_dir / "hidden_test.log").write_text(hidden.to_log(), encoding="utf-8")
            _write_json(task_run_dir / "result.json", result.model_dump(mode="json"))
            results.append(result)
            continue
        else:
            task_timeout = task.timeout_seconds or timeout
            visible = run_commands(
                task.visible_tests,
                workspace.repo_dir,
                timeout_seconds=task_timeout,
            )
            inject_hidden_tests(repo_root, workspace.repo_dir)
            hidden = run_commands(
                task.hidden_tests,
                workspace.repo_dir,
                timeout_seconds=task_timeout,
            )
        (task_run_dir / "visible_test.log").write_text(visible.to_log(), encoding="utf-8")
        (task_run_dir / "hidden_test.log").write_text(hidden.to_log(), encoding="utf-8")

        risk_report = score_changed_files(parse_patch_text(patch_text), config.risk)
        _write_json(task_run_dir / "risk.json", risk_report.model_dump(mode="json"))
        (task_run_dir / "risk.md").write_text(render_risk_markdown(risk_report), encoding="utf-8")
        result = grade_task(
            task,
            agent=agent,
            visible=visible,
            hidden=hidden,
            risk_report=risk_report,
            patch_text=patch_text,
            artifacts_dir=task_run_dir,
        )
        _write_json(task_run_dir / "result.json", result.model_dump(mode="json"))
        results.append(result)

    passed = sum(1 for result in results if result.success)
    visible_passes = sum(1 for result in results if result.visible_pass)
    hidden_passes = sum(1 for result in results if result.hidden_pass)
    average_risk = (
        sum(result.risk_score for result in results) / len(results) if results else 0.0
    )
    summary = EvalRunSummary(
        run_id=run_id,
        agent=agent,
        tasks_total=len(results),
        tasks_passed=passed,
        visible_pass_rate=visible_passes / len(results) if results else 0.0,
        hidden_pass_rate=hidden_passes / len(results) if results else 0.0,
        average_risk_score=average_risk,
        results=results,
        output_dir=str(output_dir),
    )
    _write_json(output_dir / "summary.json", summary.model_dump(mode="json"))
    (output_dir / "summary.md").write_text(render_eval_markdown(summary), encoding="utf-8")
    return summary


def render_eval_markdown(summary: EvalRunSummary) -> str:
    lines = [
        "# AgentDoctor Eval Summary",
        "",
        f"- Agent: `{summary.agent}`",
        f"- Tasks: **{summary.tasks_passed}/{summary.tasks_total} passed**",
        f"- Visible pass rate: **{summary.visible_pass_rate:.0%}**",
        f"- Hidden pass rate: **{summary.hidden_pass_rate:.0%}**",
        f"- Average risk score: **{summary.average_risk_score:.1f}**",
        "",
        "## Tasks",
        "",
    ]
    if not summary.results:
        lines.append("- No tasks matched the selected path/split.")
    for result in summary.results:
        status = "PASS" if result.success else "FAIL"
        failures = ", ".join(result.failure_modes) if result.failure_modes else "none"
        lines.append(
            f"- **{status}** `{result.task_id}`: risk {result.risk_score}, "
            f"visible={result.visible_pass}, hidden={result.hidden_pass}, failures={failures}"
        )
    return "\n".join(lines) + "\n"


def render_task(task: EvalTask) -> str:
    return "\n".join(
        [
            f"# {task.title}",
            "",
            f"- ID: `{task.id}`",
            f"- Type: `{task.type}`",
            f"- Difficulty: `{task.difficulty}`",
            f"- Split: `{task.split}`",
            "",
            "## Prompt",
            "",
            task.prompt,
            "",
            "## Visible Tests",
            "",
            *[f"- `{command}`" for command in task.visible_tests],
            "",
            "## Hidden Tests",
            "",
            *([f"- `{command}`" for command in task.hidden_tests] or ["- None"]),
            "",
            "## File Constraints",
            "",
            f"- Expected: {', '.join(task.expected_files) or 'none'}",
            f"- Allowed: {', '.join(task.allowed_files) or 'none'}",
            f"- Forbidden: {', '.join(task.forbidden_files) or 'none'}",
        ]
    )
