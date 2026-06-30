"""Language, framework, and package manager detection."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agentdoctor.scan.files import has_file, to_repo_path

PYTHON_MARKERS = {
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "requirements.txt",
    "poetry.lock",
    "uv.lock",
    "tox.ini",
    "noxfile.py",
}
JS_MARKERS = {
    "package.json",
    "tsconfig.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "package-lock.json",
}


def _read_package_json(root: Path) -> dict[str, Any]:
    package_path = root / "package.json"
    if not package_path.exists():
        return {}
    try:
        raw = json.loads(package_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return {}
    return raw if isinstance(raw, dict) else {}


def detect_languages(root: Path, files: list[Path]) -> list[str]:
    rels = {to_repo_path(root, file) for file in files}
    languages: set[str] = set()
    if PYTHON_MARKERS & rels or any(path.suffix == ".py" for path in files):
        languages.add("python")
    if JS_MARKERS & rels or any(path.suffix in {".js", ".jsx", ".ts", ".tsx"} for path in files):
        if any(path.suffix in {".ts", ".tsx"} for path in files) or "tsconfig.json" in rels:
            languages.add("typescript")
        else:
            languages.add("javascript")
    if has_file(root, "go.mod") or any(path.suffix == ".go" for path in files):
        languages.add("go")
    if has_file(root, "Cargo.toml") or any(path.suffix == ".rs" for path in files):
        languages.add("rust")
    if any(path.suffix in {".java", ".gradle"} for path in files) or has_file(root, "pom.xml"):
        languages.add("java")
    order = ["python", "typescript", "javascript", "go", "rust", "java"]
    return [language for language in order if language in languages]


def detect_package_managers(root: Path) -> list[str]:
    managers: list[str] = []
    markers = [
        ("poetry.lock", "poetry"),
        ("uv.lock", "uv"),
        ("requirements.txt", "pip"),
        ("pyproject.toml", "pip"),
        ("pnpm-lock.yaml", "pnpm"),
        ("yarn.lock", "yarn"),
        ("package-lock.json", "npm"),
        ("package.json", "npm"),
        ("go.mod", "go"),
        ("Cargo.toml", "cargo"),
        ("pom.xml", "maven"),
        ("build.gradle", "gradle"),
        ("build.gradle.kts", "gradle"),
    ]
    for marker, manager in markers:
        if has_file(root, marker) and manager not in managers:
            managers.append(manager)
    return managers


def detect_frameworks(root: Path) -> list[str]:
    package = _read_package_json(root)
    deps: dict[str, Any] = {}
    for key in ("dependencies", "devDependencies"):
        value = package.get(key)
        if isinstance(value, dict):
            deps.update(value)

    frameworks: set[str] = set()
    for package_name, framework in {
        "react": "react",
        "next": "nextjs",
        "vue": "vue",
        "svelte": "svelte",
        "express": "express",
        "fastify": "fastify",
        "pytest": "pytest",
        "django": "django",
        "flask": "flask",
        "fastapi": "fastapi",
    }.items():
        if package_name in deps:
            frameworks.add(framework)

    pyproject = root / "pyproject.toml"
    if pyproject.exists():
        text = pyproject.read_text(encoding="utf-8", errors="ignore").lower()
        for token, framework in {
            "pytest": "pytest",
            "django": "django",
            "flask": "flask",
            "fastapi": "fastapi",
        }.items():
            if token in text:
                frameworks.add(framework)

    return sorted(frameworks)
