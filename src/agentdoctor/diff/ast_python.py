"""Lightweight Python semantic diff heuristics."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from agentdoctor.models import ChangedFile

PUBLIC_DEF_RE = re.compile(r"^[+-]\s*def\s+([A-Za-z][A-Za-z0-9_]*)\s*\(")
PUBLIC_CLASS_RE = re.compile(r"^[+-]\s*class\s+([A-Za-z][A-Za-z0-9_]*)\b")
VALIDATION_RE = re.compile(
    r"^-\s*(if|elif|assert)\b.*"
    r"(isinstance|validate|required|invalid|raise|ValueError|TypeError)"
)


@dataclass(frozen=True)
class PythonSemanticFeatures:
    public_function_signature_files: list[str] = field(default_factory=list)
    public_class_signature_files: list[str] = field(default_factory=list)
    broad_except_files: list[str] = field(default_factory=list)
    eval_exec_files: list[str] = field(default_factory=list)
    shell_true_files: list[str] = field(default_factory=list)
    validation_removed_files: list[str] = field(default_factory=list)
    exception_handling_removed_files: list[str] = field(default_factory=list)


def _added_lines(file: ChangedFile) -> list[str]:
    return [
        line
        for hunk in file.hunks
        for line in hunk.splitlines()
        if line.startswith("+") and not line.startswith("+++")
    ]


def _removed_lines(file: ChangedFile) -> list[str]:
    return [
        line
        for hunk in file.hunks
        for line in hunk.splitlines()
        if line.startswith("-") and not line.startswith("---")
    ]


def analyze_python_changes(changed_files: list[ChangedFile]) -> PythonSemanticFeatures:
    function_files: list[str] = []
    class_files: list[str] = []
    broad_except_files: list[str] = []
    eval_exec_files: list[str] = []
    shell_true_files: list[str] = []
    validation_removed_files: list[str] = []
    exception_removed_files: list[str] = []

    for file in changed_files:
        if not file.path.endswith(".py"):
            continue
        added = _added_lines(file)
        removed = _removed_lines(file)
        changed_signature_lines = added + removed
        if any(
            PUBLIC_DEF_RE.search(line) and not line.lstrip("+- ").startswith("def _")
            for line in changed_signature_lines
        ):
            function_files.append(file.path)
        if any(
            PUBLIC_CLASS_RE.search(line) and not line.lstrip("+- ").startswith("class _")
            for line in changed_signature_lines
        ):
            class_files.append(file.path)
        if any(re.search(r"^\+\s*except\s*(Exception|BaseException)?\s*:", line) for line in added):
            broad_except_files.append(file.path)
        if any(re.search(r"\b(eval|exec)\s*\(", line) for line in added):
            eval_exec_files.append(file.path)
        if any("shell=True" in line.replace(" ", "") for line in added):
            shell_true_files.append(file.path)
        if any(VALIDATION_RE.search(line) for line in removed):
            validation_removed_files.append(file.path)
        if any(re.search(r"^-\s*(try:|except\b|finally:)", line) for line in removed):
            exception_removed_files.append(file.path)

    return PythonSemanticFeatures(
        public_function_signature_files=sorted(set(function_files)),
        public_class_signature_files=sorted(set(class_files)),
        broad_except_files=sorted(set(broad_except_files)),
        eval_exec_files=sorted(set(eval_exec_files)),
        shell_true_files=sorted(set(shell_true_files)),
        validation_removed_files=sorted(set(validation_removed_files)),
        exception_handling_removed_files=sorted(set(exception_removed_files)),
    )
