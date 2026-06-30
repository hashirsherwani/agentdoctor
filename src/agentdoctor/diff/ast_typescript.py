"""Line-based TypeScript semantic diff heuristics."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from agentdoctor.models import ChangedFile

EXPORT_RE = re.compile(
    r"^[+-]\s*export\s+(async\s+)?"
    r"(function|class|interface|type|const|let|var)\b"
)
VALIDATION_RE = re.compile(
    r"^-\s*(if|else if|throw|assert)\b.*(validate|required|invalid|Error|typeof)"
)


@dataclass(frozen=True)
class TypeScriptSemanticFeatures:
    exported_symbol_files: list[str] = field(default_factory=list)
    any_introduced_files: list[str] = field(default_factory=list)
    public_index_files: list[str] = field(default_factory=list)
    validation_removed_files: list[str] = field(default_factory=list)
    package_dependency_files: list[str] = field(default_factory=list)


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


def analyze_typescript_changes(changed_files: list[ChangedFile]) -> TypeScriptSemanticFeatures:
    exported_files: list[str] = []
    any_files: list[str] = []
    index_files: list[str] = []
    validation_removed_files: list[str] = []
    package_files: list[str] = []

    for file in changed_files:
        path = file.path.replace("\\", "/")
        suffix = "." + path.rsplit(".", 1)[-1] if "." in path else ""
        if path == "package.json":
            package_files.append(path)
        if suffix not in {".ts", ".tsx", ".js", ".jsx"}:
            continue
        added = _added_lines(file)
        removed = _removed_lines(file)
        if any(EXPORT_RE.search(line) for line in added + removed):
            exported_files.append(path)
        if any(re.search(r"[:<,]\s*any\b|\bas\s+any\b", line) for line in added):
            any_files.append(path)
        if path == "src/index.ts" or path.endswith("/src/index.ts") or path == "index.ts":
            index_files.append(path)
        if any(VALIDATION_RE.search(line) for line in removed):
            validation_removed_files.append(path)

    return TypeScriptSemanticFeatures(
        exported_symbol_files=sorted(set(exported_files)),
        any_introduced_files=sorted(set(any_files)),
        public_index_files=sorted(set(index_files)),
        validation_removed_files=sorted(set(validation_removed_files)),
        package_dependency_files=sorted(set(package_files)),
    )
