# LinkedIn Launch Draft

I built AgentDoctor — CI for AI coding agents.

Coding agents are getting good at producing code that passes visible tests. But in real repos, the harder question is different:

> Is this patch safe, reviewable, repo-consistent, and unlikely to break hidden invariants?

AgentDoctor is a local-first CLI that:

- scans your repo for agent readiness
- generates `AGENTS.md`, `CLAUDE.md`, and GitHub Copilot instructions
- scores AI-generated patch risk
- runs repo-specific reliability evals
- optimizes `AGENTS.md` using before/after evidence
- integrates with GitHub Actions

The goal is not another coding agent. The goal is the reliability layer around coding agents.

Normal CI asks: does the code pass tests?

AgentDoctor asks: can you trust this agent patch in this repo?

GitHub: <link>
