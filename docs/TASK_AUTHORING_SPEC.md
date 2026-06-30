# Eval Task and Hidden-Test Authoring Specification

AgentDoctor should make eval/optimize approachable by helping maintainers create tasks and hidden tests.

## Commands

```bash
agentdoctor task suggest
agentdoctor task scaffold --title "..."
agentdoctor task scaffold --from-diff origin/main...HEAD
agentdoctor task validate --tasks .agentdoctor/tasks
```

## Principle

The tool can suggest and scaffold. The maintainer owns correctness. Do not present generated hidden tests as authoritative.

## Suggestion inputs

- scanner output
- discovered tests
- risky/generated/public paths
- recent git history
- package/framework conventions

## Suggestion output

Each suggestion must include title, prompt draft, visible tests, hidden-test ideas, expected files, forbidden files, rationale, and confidence.

## Hidden-test isolation

Hidden tests must not be available to the agent during task execution. The runner should exclude `.agentdoctor/hidden/**` from the agent workspace and inject it only during grading.

## Domain templates

Quant/feature-engineering templates should include no-target-leakage, no-future-column, deterministic output, golden-output preservation, and no input mutation checks.

Web/API templates should include auth/permission, validation, backwards compatibility, and migration-safety checks.
