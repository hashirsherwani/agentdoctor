# Limitations

AgentDoctor v1 is deterministic and rule-based. That makes it predictable and offline, but
it also means the tool cannot prove business correctness or infer every project convention.

- Risk scores prioritize review attention; they are not security proofs.
- Hidden tests must be authored and maintained by the repository owner.
- TypeScript semantic checks are line-based heuristics.
- The Codex adapter requires an installed `codex` executable unless a custom command is
  supplied.
- Automatic eval commands execute local task commands, so only run tasks from repositories
  you trust.

The recommended workflow is to start in comment-only mode, tune `agentdoctor.yml`, add a
small set of high-value hidden tests, and then decide whether to enforce `fail-on` thresholds
in CI.
