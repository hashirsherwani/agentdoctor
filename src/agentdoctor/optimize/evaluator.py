"""Evaluate candidate instruction edits in isolated repository copies."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from agentdoctor.config import AgentDoctorConfig
from agentdoctor.eval.runner import run_eval
from agentdoctor.eval.worktree import create_workspace
from agentdoctor.models import EvalRunSummary
from agentdoctor.optimize.candidate_generator import (
    InstructionCandidate,
    format_candidate_section,
)


def _resolve_tasks_path(tasks_path: str | Path, root: Path) -> Path:
    path = Path(tasks_path)
    return path if path.is_absolute() else (root / path).resolve()


def apply_candidate_to_target(
    *,
    repo_dir: Path,
    target: Path,
    candidate: InstructionCandidate,
    max_instruction_bytes: int,
) -> Path:
    """Append candidate guidance to a target instruction file in a workspace."""

    target_path = repo_dir / target
    existing = target_path.read_text(encoding="utf-8") if target_path.exists() else ""
    content = existing.rstrip() + format_candidate_section(candidate)
    encoded_size = len(content.encode("utf-8"))
    if encoded_size > max_instruction_bytes:
        msg = (
            f"Candidate {candidate.id} would make {target.as_posix()} "
            f"{encoded_size} bytes, above configured limit {max_instruction_bytes}."
        )
        raise ValueError(msg)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(content, encoding="utf-8")
    return target_path


def evaluate_candidate(
    *,
    root: str | Path,
    tasks_path: str | Path,
    agent: str,
    agent_command: str | None,
    target: Path,
    candidate: InstructionCandidate,
    output_dir: str | Path,
    config: AgentDoctorConfig,
    split: str = "train",
    expose_hidden_tests: bool = False,
) -> EvalRunSummary:
    """Apply a candidate in a temp repo and run eval against that repo."""

    repo_root = Path(root).resolve()
    candidate_output = Path(output_dir)
    candidate_output.mkdir(parents=True, exist_ok=True)
    tasks_absolute = _resolve_tasks_path(tasks_path, repo_root)

    with tempfile.TemporaryDirectory(prefix="agentdoctor-optimize-") as temp_name:
        temp_dir = Path(temp_name)
        workspace = create_workspace(repo_root, temp_dir, expose_hidden_tests=True)
        candidate_repo = workspace.repo_dir
        apply_candidate_to_target(
            repo_dir=candidate_repo,
            target=target,
            candidate=candidate,
            max_instruction_bytes=config.optimizer.max_instruction_bytes,
        )
        eval_output = candidate_output / "eval"
        summary = run_eval(
            root=candidate_repo,
            tasks_path=tasks_absolute,
            agent=agent,
            agent_command=agent_command,
            split=split,
            output=eval_output,
            expose_hidden_tests=expose_hidden_tests,
        )
        target_snapshot = candidate_repo / target
        if target_snapshot.exists():
            shutil.copy2(target_snapshot, candidate_output / target.name)
    return summary
