# AgentDoctor Architecture

AgentDoctor is a local-first Python CLI. It is intentionally modular so that scan/init/risk are useful without the heavier eval/optimizer system.

## High-level architecture

```text
CLI -> Config -> Module Runner -> Models -> Reports
```

Core modules:

```text
scan/          repository discovery and readiness scoring
instructions/ generated agent instruction files
diff/          patch parsing and feature extraction
risk/          transparent rule-based risk scoring
eval/          task loading, worktree isolation, grading
agents/        manual, command, Codex adapters
optimize/      failure classification and instruction optimization
report/        Markdown, JSON, static HTML outputs
integrations/  GitHub Action/PR comment helpers
```

## Data flow: scan/init

1. `agentdoctor scan` walks the repo.
2. Scanner emits `RepoScanResult`.
3. Readiness scorer adds score/findings.
4. `agentdoctor init` uses `RepoScanResult` to render templates.
5. Generated files are written or displayed in dry-run mode.

## Data flow: risk

1. User provides git diff range or patch file.
2. Diff parser extracts changed files/hunks.
3. Feature extractor combines diff facts with `agentdoctor.yml` risk config.
4. Rule engine assigns score and reasons.
5. Reporter emits text, Markdown, or JSON.

## Data flow: eval

1. Task loader reads YAML tasks.
2. Runner creates isolated worktree/copy for each task.
3. Agent adapter applies changes.
4. Test runner executes visible and hidden tests.
5. Risk scorer scores resulting diff.
6. Grader combines tests/risk/file constraints.
7. Artifacts and summary are written.

## Data flow: optimize

1. Baseline eval run is created.
2. Failure classifier maps results to taxonomy.
3. Candidate generator proposes instruction edits.
4. Candidate evaluator applies edits and reruns tasks.
5. Selector accepts/rejects candidates.
6. Before/after report is produced.

## Local-first design

No repo content is uploaded by default. External agents are invoked only when the user selects an adapter or command.
