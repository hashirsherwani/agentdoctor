# AGENTS.md Optimizer Specification

The optimizer improves repo instructions and proves whether the change helps.

## Goal

Turn failures into instruction edits, then test those edits.

## Non-goal

Do not pretend instruction edits always help. The optimizer must reject edits that overfit or worsen patch quality.

## Baseline

Run eval on tasks using current instructions. Save baseline metrics.

## Failure classification

Use eval/risk results to classify failures into taxonomy:

- test_not_run
- wrong_test_command
- generated_file_edited
- public_api_changed
- forbidden_file_touched
- no_tests_added
- hidden_invariant_broken
- wrong_module_edited
- patch_bloat_high
- dependency_added_unnecessarily
- legacy_code_modified
- security_sensitive_change
- incomplete_fix
- overfit_to_visible_test

## Candidate generation

Deterministic mapping examples:

- `test_not_run` -> add verification command section
- `generated_file_edited` -> add generated-file policy
- `public_api_changed` -> add public API change policy
- `no_tests_added` -> add test-change requirement
- `patch_bloat_high` -> add small-patch/relevant-files policy
- `wrong_module_edited` -> add architecture map rule if expected files known

## Candidate selection

A candidate is accepted if it improves holdout or aggregate metrics without unacceptable degradation:

- hidden pass improves >= 5pp OR high-risk rate drops >= 10pp
- visible pass does not drop > 2pp
- patch bloat does not worsen > 10%
- no increase in forbidden-file touch rate

## Apply mode

Default: produce report only.

`--apply`: update target file with accepted snippets.

Always make a backup:

```text
AGENTS.md.agentdoctor.bak
```

## Report

Must include:

- baseline metrics
- optimized metrics
- accepted snippets
- rejected snippets
- reason for each rejection
- before/after diff
