# Implementation Plan: Analysis and Run Checker

**Branch**: `006-analysis` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/006-analysis/spec.md`

## Summary

A PC package, `src/analysis/`, with four parts:

- **Loading:** it loads a run (config, `output.csv`, optional `errors.log`) and links retries
  into journeys (D4, research R1).
- **Metrics:** total, waiting and travel time as average / p95 / max, plus full arrivals, failed
  requests and undelivered passengers (D21).
- **Comparison and charts:** it compares runs and saves matplotlib charts (D16).
- **Run checker:** the nine invariants of T2, checked from the files alone (research R4, R5).

Two console scripts expose it: `analyze` and `check-run`. A randomized test suite runs the
simulator on generated scenarios and checks every run (research R6). An end-to-end test drives
the whole command-line pipeline.

## Technical Context

**Language/Version**: Python ≥ 3.11 (CI uses 3.12). PC only.

**Primary Dependencies**:
- Standard library: `csv`, `math`, `argparse`, `collections`, `re`.
- matplotlib, for charts only (D16). It is new in `dependencies`.
- `contract_io`, `elevator_core.rules` (travel time for rule 6).

**Storage**: input contract files plus `errors.log`. Output: text on stdout, PNG files.

**Testing**: pytest. Unit tests per module, one test per checker rule with a file broken on
purpose, randomized invariant scenarios (`tests/invariants/`), and a CLI pipeline test
(`tests/integration/`).

**Target Platform**: PC (macOS/Linux, CI on Ubuntu).

**Project Type**: Library + 2 CLIs.

**Performance Goals**: analyze and check one hour of `up_peak` in under 5 s each (SC-004).

**Constraints**:
- The checker only reads files, never the simulator's internals, so it works for any team.
- matplotlib is imported only by `analysis.charts`.

**Scale/Scope**: about 6 modules (about 600 lines) and about 8 test modules.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|---|---|---|
| I. Contract immutable | It only reads contract files and our own `errors.log`. Nothing in the contract changes. | ✅ |
| II. Any compliant algorithm runs | The tools read output files only, so they work for any algorithm and any team's simulator. Unknown retry naming gives warnings, not failures (D21). | ✅ |
| III. Simulator inputs contract-only | The simulator is not touched. Random scenarios are contract configs, and their randomness comes from fixed seeds. | ✅ |
| IV. One allocation core | `elevator_core` is not changed. Rule 6 reuses `rules.MotionModel` for travel time. | ✅ |
| V. Design before code, tests | Spec → plan → tasks. Every rule and metric is tested first (TDD). | ✅ |

Re-check after design: no change. ✅

## Project Structure

### Documentation (this feature)

```text
specs/006-analysis/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md, tasks.md
├── checklists/requirements.md
└── contracts/analysis-api.md, contracts/cli.md
```

### Source Code (repository root)

```text
src/analysis/
├── __init__.py      exports RunData, Metrics, compare, same_passengers, check_run
├── run.py           Attempt, Journey, RunData, read_errors, passenger_of (R1)
├── metrics.py       Stat, Metrics, compare, same_passengers, format tables
├── charts.py        wait_histogram, compare_bars (matplotlib, Agg)
├── checker.py       RuleResult, CheckReport, check_run, one function per rule
├── cli.py           analyze
└── check_cli.py     check-run

tests/unit/analysis/
├── analysis_fixtures.py       write small runs by hand
├── test_analysis_run.py       linking, errors log
├── test_analysis_metrics.py   golden example, retry chain, undelivered, stats, compare
├── test_analysis_charts.py    PNG files
├── test_analyze_cli.py
├── test_checker.py            one broken file per rule, warnings, real simulator run
└── test_check_run_cli.py
tests/invariants/
├── scenarios.py               random valid configs from seeds
└── test_invariants.py         simulate + check, rule 8 twice
tests/integration/test_pipeline.py   generate → algo-server → simulate → check-run → analyze
```

**Structure Decision**: one `analysis` package for both tools, because they share run loading
and journey linking. The checker lives in `src` (not only in tests) because it is a user tool
(T2).

## Complexity Tracking

No violations.
