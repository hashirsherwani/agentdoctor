"""Check production Python code for unfinished implementation markers."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "src"
FORBIDDEN_TEXT = ("NotImplementedError", "TODO", "not implemented")


def _is_bare_pass(node: ast.AST) -> bool:
    return isinstance(node, ast.Pass)


def check_file(path: Path) -> list[str]:
    """Return placeholder findings for one source file."""

    findings: list[str] = []
    text = path.read_text(encoding="utf-8")
    relative = path.relative_to(ROOT)
    for marker in FORBIDDEN_TEXT:
        if marker in text:
            findings.append(f"{relative}: contains {marker!r}")

    tree = ast.parse(text, filename=str(path))
    for node in ast.walk(tree):
        if _is_bare_pass(node):
            findings.append(f"{relative}:{node.lineno}: contains bare pass")
    return findings


def main() -> int:
    findings: list[str] = []
    for path in sorted(SOURCE_DIR.rglob("*.py")):
        findings.extend(check_file(path))

    if findings:
        for finding in findings:
            print(finding)
        return 1
    print("No production placeholders found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
