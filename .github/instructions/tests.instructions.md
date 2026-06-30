---
applyTo: "**/test_*.py,**/*_test.py,**/*.test.ts,**/*.spec.ts,tests/**"
---

# Test Instructions

Use the narrowest relevant test command first, then broaden verification when the change touches shared behavior.

- Test command candidate: `pytest`

- Add regression coverage for behavior changes.
- Keep hidden or generated test artifacts out of production source.
- Do not remove existing assertions unless the task explicitly updates the expected behavior.
