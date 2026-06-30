# Risk Scoring Specification

The risk scorer is a transparent review-prioritization signal. It does not prove correctness.

## Risk levels

| Score | Level |
|---:|---|
| 0-29 | low |
| 30-59 | medium |
| 60-79 | high |
| 80-100 | critical |

## Base scoring rules

Start at 0 and add/subtract. Clamp to `[0, 100]`.

### File/path rules

| Signal | Points |
|---|---:|
| Source files changed and no tests changed | +15 |
| Generated file touched | +25 |
| Public API file touched | +18 |
| Public API touched without docs/tests | +25 |
| CI workflow changed | +15 |
| Dependency manifest changed | +15 |
| Lockfile changed | +10 |
| Auth/security path changed | +25 |
| Payment/billing path changed | +25 |
| Migration/schema path changed | +20 |
| Infra/deploy path changed | +15 |
| File deletion | +10 |
| More than 8 files touched | +10 |
| More than 20 files touched | +20 |
| More than 500 LOC changed | +10 |
| More than 1500 LOC changed | +20 |

### Test/documentation rules

| Signal | Points |
|---|---:|
| Relevant tests added/updated | -10 |
| Docs updated for public API change | -8 |
| Test-only change | -15 |
| Docs-only change | -20 |
| Snapshots changed without source explanation | +10 |

### Python semantic rules

| Signal | Points |
|---|---:|
| Public function signature changed | +18 |
| Public class signature changed | +18 |
| Broad `except` introduced | +10 |
| `eval` or `exec` introduced | +30 |
| `shell=True` introduced | +25 |
| validation-like branch removed | +15 |
| exception handling removed | +10 |

### TypeScript semantic rules

| Signal | Points |
|---|---:|
| exported symbol changed | +18 |
| `any` introduced | +8 |
| `src/index.ts` or package export changed | +18 |
| validation-like branch removed | +15 |
| package dependency changed | +15 |

### Agent/eval rules

| Signal | Points |
|---|---:|
| Tests not run or not recorded | +10 |
| Visible tests fail | +30 |
| Hidden tests fail | +40 |
| Forbidden file touched | +40 |
| Expected file not touched | +10 |
| Patch bloat > 2x expected | +15 |
| Patch bloat > 4x expected | +25 |

## Reviewer focus selection

Select up to 8 files, ordered by:

1. Dangerous paths
2. Public API paths
3. Generated files
4. High LOC changed
5. Source files with no nearby tests

## Suggested actions

Map risk level to actions:

- low: normal review
- medium: focused reviewer attention
- high: require senior/domain review and tests
- critical: block until reduced scope or explicit security/platform review
