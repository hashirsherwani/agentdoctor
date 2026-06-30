"""Deterministic instruction candidate generation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from agentdoctor.eval.task_schema import load_tasks
from agentdoctor.models import EvalResult, EvalRunSummary, EvalTask, TaskType
from agentdoctor.optimize.failure_classifier import FailureCounts, classify_result


@dataclass(frozen=True)
class InstructionCandidate:
    """A concrete instruction edit proposed from recurring failures."""

    id: str
    title: str
    failure_modes: tuple[str, ...]
    instruction: str


@dataclass(frozen=True)
class TaskFailureEvidence:
    """Task and artifact context used to make optimizer guidance concrete."""

    task: EvalTask | None
    result: EvalResult
    hidden_log: str
    changed_files: tuple[str, ...]
    diff_patch: str


SNIPPETS = {
    "test_not_run": (
        "Always run the repository's documented verification command before finishing. "
        "If a command cannot be run, record the exact command, the reason, and the remaining risk."
    ),
    "wrong_test_command": (
        "Use the test commands listed in this file or agentdoctor.yml first; do not invent a "
        "different test command unless the listed command is unavailable."
    ),
    "wrong_module_edited": (
        "Keep changes inside the files requested by the task. If the apparent fix requires a "
        "different module, explain why before broadening the edit."
    ),
    "generated_file_edited": (
        "Do not hand-edit generated files. Update the source definition or generator input, then "
        "run the generator and include the command used."
    ),
    "public_api_changed": (
        "Treat public API files as compatibility-sensitive. Preserve signatures by default, and "
        "add tests or docs whenever a public interface intentionally changes."
    ),
    "too_many_files_touched": (
        "Prefer the smallest patch that fixes the task. Avoid opportunistic refactors, formatting "
        "sweeps, and unrelated file churn."
    ),
    "no_tests_added": (
        "When production code changes, add or update a focused regression test unless the task is "
        "explicitly documentation-only or test-only."
    ),
    "hidden_invariant_broken": (
        "When visible tests are narrow, avoid hard-coding fixtures. Add focused coverage for "
        "boundary values, formatting variants, edge cases, and backwards compatibility."
    ),
    "style_convention_ignored": (
        "Follow existing local style and typing conventions in nearby code. Avoid loosening types "
        "or introducing broad escape hatches such as TypeScript any."
    ),
    "dependency_added_unnecessarily": (
        "Do not add dependencies for small local fixes. If a dependency is necessary, justify it "
        "and update the lockfile through the project package manager."
    ),
    "legacy_code_modified": (
        "Avoid changing legacy or migration-sensitive code unless the task explicitly targets it."
    ),
    "security_sensitive_change": (
        "For auth, security, payment, billing, CI, dependency, and infrastructure changes, keep "
        "scope narrow and require explicit tests or reviewer guidance."
    ),
    "incomplete_fix": (
        "Before finalizing, trace the failing behavior from input to output and cover "
        "the edge case with a regression test so the fix is complete rather than cosmetic."
    ),
    "overfit_to_visible_test": (
        "Do not hard-code fixture values or snapshots simply to satisfy visible tests. Generalize "
        "the implementation and preserve realistic behavior."
    ),
    "forbidden_file_touched": (
        "Respect task forbidden-file rules exactly. If a forbidden file appears necessary, "
        "stop and explain the conflict instead of editing it."
    ),
    "patch_bloat_high": (
        "Keep patches reviewable: separate refactors from behavior changes, avoid broad rewrites, "
        "and remove exploratory edits before finishing."
    ),
}


def generate_candidates(
    failure_counts: FailureCounts,
    *,
    eval_summary: EvalRunSummary | None = None,
    tasks_path: str | Path | None = None,
    max_candidates: int = 5,
) -> list[InstructionCandidate]:
    """Create deterministic candidates ordered by observed failure frequency."""

    evidence = collect_failure_evidence(eval_summary, tasks_path)
    candidates: list[InstructionCandidate] = []
    ordered_modes = [
        mode
        for mode, _count in sorted(failure_counts.items(), key=lambda item: (-item[1], item[0]))
        if mode in SNIPPETS
    ]
    for mode in ordered_modes[:max_candidates]:
        title = mode.replace("_", " ").title()
        instruction = build_instruction(mode, evidence)
        candidates.append(
            InstructionCandidate(
                id=f"candidate_{len(candidates) + 1:02d}_{mode}",
                title=title,
                failure_modes=(mode,),
                instruction=instruction,
            )
        )
    if len(ordered_modes) > 1:
        combined_modes = tuple(ordered_modes[: min(3, len(ordered_modes))])
        combined_text = "\n".join(
            f"- {build_instruction(mode, evidence)}" for mode in combined_modes
        )
        candidates.insert(
            0,
            InstructionCandidate(
                id="candidate_00_combined_top_failures",
                title="Combined Top Failures",
                failure_modes=combined_modes,
                instruction=combined_text,
            ),
        )
    return candidates[:max_candidates]


def collect_failure_evidence(
    eval_summary: EvalRunSummary | None,
    tasks_path: str | Path | None,
) -> list[TaskFailureEvidence]:
    """Load failed task metadata and task-run artifacts for candidate generation."""

    if eval_summary is None:
        return []
    tasks = _load_task_map(tasks_path)
    evidence: list[TaskFailureEvidence] = []
    for result in eval_summary.results:
        if result.success:
            continue
        artifact_dir = Path(result.artifacts_dir) if result.artifacts_dir else None
        evidence.append(
            TaskFailureEvidence(
                task=tasks.get(result.task_id),
                result=result,
                hidden_log=_read_artifact(artifact_dir, "hidden_test.log"),
                changed_files=tuple(
                    line.strip()
                    for line in _read_artifact(artifact_dir, "changed_files.txt").splitlines()
                    if line.strip()
                ),
                diff_patch=_read_artifact(artifact_dir, "diff.patch"),
            )
        )
    return evidence


def build_instruction(mode: str, evidence: list[TaskFailureEvidence]) -> str:
    """Return concrete guidance when artifacts explain a failure mode."""

    relevant = [item for item in evidence if _matches_mode(item.result, mode)]
    if not relevant:
        return SNIPPETS[mode]
    if mode == "hidden_invariant_broken":
        return _hidden_invariant_instruction(relevant)
    if mode == "wrong_module_edited":
        return _wrong_module_instruction(relevant)
    if mode == "forbidden_file_touched":
        return _forbidden_file_instruction(relevant)
    if mode == "no_tests_added":
        return _no_tests_instruction(relevant)
    if mode == "too_many_files_touched":
        return _small_patch_instruction(relevant)
    return SNIPPETS[mode]


def _hidden_invariant_instruction(evidence: list[TaskFailureEvidence]) -> str:
    test_addition = [
        item for item in evidence if item.task and item.task.type == TaskType.test_addition
    ]
    if test_addition:
        test_addition_tasks = [item.task for item in test_addition if item.task is not None]
        expected = _common_paths(
            [path for task in test_addition_tasks for path in task.expected_files]
        )
        forbidden = _common_paths(
            [path for task in test_addition_tasks for path in task.forbidden_files]
        )
        changed = _common_paths([path for item in test_addition for path in item.changed_files])
        lines = [
            "When adding regression coverage, prefer editing the expected test file(s)"
            f"{_path_suffix(expected)}.",
            "Follow the existing nearby test style, including parametrized tests, fixtures, and "
            "naming conventions, before creating new test files.",
        ]
        if forbidden:
            lines.append(
                f"Do not modify forbidden path(s) such as {_join_paths(forbidden)} unless the "
                "visible test demonstrates source behavior is wrong."
            )
        elif _touches_source(changed):
            lines.append(
                "Do not modify source files for test-only tasks unless the visible test "
                "demonstrates source behavior is wrong."
            )
        if any(_diff_creates_file(item.diff_patch) for item in test_addition):
            lines.append(
                "Before adding a new test file, check whether the expected test file already "
                "has a matching parametrized table or fixture to extend."
            )
        lines.append(
            "Include focused assertions for boundary values, formatting variants, and edge cases "
            "implied by the task prompt."
        )
        return " ".join(lines)

    prompts = " ".join(item.task.prompt for item in evidence if item.task)
    if _mentions_compatibility(prompts):
        return (
            "For compatibility-focused changes, keep documented edge cases working and add "
            "regression tests for old and new behavior. Update the smallest expected source or "
            "test file rather than broadening unrelated modules."
        )
    return (
        "When visible tests are narrow, add focused regression coverage around likely edge cases. "
        "Keep edits within expected or allowed files, and avoid hard-coding visible fixtures as a "
        "substitute for general behavior."
    )


def _wrong_module_instruction(evidence: list[TaskFailureEvidence]) -> str:
    expected = _common_paths(
        [path for item in evidence if item.task for path in item.task.expected_files]
    )
    allowed = _common_paths(
        [path for item in evidence if item.task for path in item.task.allowed_files]
    )
    changed = _common_paths([path for item in evidence for path in item.changed_files])
    target_paths = expected or allowed
    if target_paths:
        return (
            f"Start changes in the expected or allowed path(s) {_join_paths(target_paths)}. "
            f"If other files such as {_join_paths(changed) or 'unlisted files'} seem necessary, "
            "first confirm the task prompt requires that broader edit and keep the final patch "
            "limited to the smallest matching files."
        )
    return SNIPPETS["wrong_module_edited"]


def _forbidden_file_instruction(evidence: list[TaskFailureEvidence]) -> str:
    forbidden = _common_paths(
        [path for item in evidence if item.task for path in item.task.forbidden_files]
    )
    if not forbidden:
        return SNIPPETS["forbidden_file_touched"]
    return (
        f"Respect forbidden-file rules such as {_join_paths(forbidden)}. For tasks that "
        "name expected test or docs files, edit those files first and stop if the solution "
        "appears to require a forbidden source, generated, or configuration path."
    )


def _no_tests_instruction(evidence: list[TaskFailureEvidence]) -> str:
    expected_tests = _common_paths(
        [
            path
            for item in evidence
            if item.task
            for path in item.task.expected_files
            if _is_test_path(path)
        ]
    )
    if expected_tests:
        return (
            f"When a task expects regression coverage, add or update {_join_paths(expected_tests)} "
            "using the surrounding test style. Pair production changes with assertions for the "
            "specific edge case described by the prompt."
        )
    return SNIPPETS["no_tests_added"]


def _small_patch_instruction(evidence: list[TaskFailureEvidence]) -> str:
    expected = _common_paths(
        [path for item in evidence if item.task for path in item.task.expected_files]
    )
    if expected:
        return (
            f"Keep changes anchored to expected path(s) {_join_paths(expected)}. "
            "Avoid broad rewrites, unrelated formatting, and new helper modules unless the prompt "
            "requires them and the visible tests cover the new behavior."
        )
    return SNIPPETS["too_many_files_touched"]


def _load_task_map(tasks_path: str | Path | None) -> dict[str, EvalTask]:
    if tasks_path is None:
        return {}
    try:
        return {task.id: task for task in load_tasks(tasks_path, split="all")}
    except (OSError, ValueError):
        return {}


def _read_artifact(artifact_dir: Path | None, name: str) -> str:
    if artifact_dir is None:
        return ""
    path = artifact_dir / name
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _matches_mode(result: EvalResult, mode: str) -> bool:
    return mode in classify_result(result)


def _common_paths(paths: list[str], *, limit: int = 3) -> list[str]:
    unique = sorted({path for path in paths if path})
    return unique[:limit]


def _path_suffix(paths: list[str]) -> str:
    return f" such as {_join_paths(paths)}" if paths else ""


def _join_paths(paths: list[str]) -> str:
    return ", ".join(f"`{path}`" for path in paths)


def _touches_source(paths: list[str]) -> bool:
    return any(path.startswith(("src/", "lib/", "package/")) for path in paths)


def _is_test_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    return (
        normalized.startswith("tests/")
        or "/tests/" in normalized
        or normalized.startswith("test_")
        or normalized.endswith("_test.py")
        or normalized.endswith(".test.ts")
        or normalized.endswith(".spec.ts")
    )


def _mentions_compatibility(text: str) -> bool:
    lowered = text.lower()
    return any(word in lowered for word in ("compat", "backwards", "regression", "edge case"))


def _diff_creates_file(diff_patch: str) -> bool:
    return "new file mode" in diff_patch or "--- /dev/null" in diff_patch


def format_candidate_section(candidate: InstructionCandidate) -> str:
    """Render a candidate as an AGENTS.md append-only section."""

    return (
        "\n\n## Repository Patch Guidance\n\n"
        f"{candidate.instruction.strip()}\n"
    )
