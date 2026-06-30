---
applyTo: "**/*.py"
---

# Python Instructions

- Prefer running `pytest` or a narrower Python test command for changed behavior.
- Keep Python lint clean with `ruff check .` when relevant.
- Preserve typing expectations checked by `mypy src`.
- Keep public function and class signatures stable unless the task explicitly asks for an API change.
- Add regression tests for bug fixes.
