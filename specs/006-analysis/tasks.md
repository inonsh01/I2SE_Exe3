# Tasks: Analysis and Run Checker

**Input**: Design documents from `specs/006-analysis/`

**Tests**: TDD (constitution V). Test tasks come before their implementation and must fail first.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [X] T001 Add matplotlib to `dependencies` and the console scripts `analyze = "analysis.cli:main"` and `check-run = "analysis.check_cli:main"` in pyproject.toml; create `src/analysis/__init__.py` and empty modules; reinstall in `.venv`

## Phase 2: Foundational

- [X] T002 Write tests for attempt linking and `errors.log` reading (research R1; data-model.md `Attempt.number`, `Journey.attempts`, `RunData.errors`) in tests/unit/analysis/test_analysis_run.py with fixtures in tests/unit/analysis/analysis_fixtures.py
- [X] T003 Implement `passenger_of`, `read_errors`, `Attempt`, `Journey`, `RunData.load` in src/analysis/run.py

**Checkpoint**: runs load and journeys link.

## Phase 3: User Story 1 - Metrics for one run (P1) 🎯 MVP

**Goal**: the metrics of one run (FR-001–FR-006).

**Independent Test**: the contract example gives 19.117 / 2.000 / 17.117; a retry chain and a failed request are counted as in D21.

- [X] T004 [US1] Write tests: golden example, retry chain, undelivered left out, failed unknown without log, empty run, nearest-rank p95 (data-model.md `Stat`, `Metrics`) in tests/unit/analysis/test_analysis_metrics.py
- [X] T005 [US1] Implement `Stat`, `Metrics.compute`, `format_metrics` in src/analysis/metrics.py
- [X] T006 [US1] Write CLI tests for one run (table, exit 2 on bad files) in tests/unit/analysis/test_analyze_cli.py, then implement `analyze` for one run in src/analysis/cli.py

## Phase 4: User Story 2 - Compare runs and charts (P2)

**Goal**: comparison and charts (FR-007–FR-010).

- [X] T007 [US2] Write tests for `compare`, `same_passengers`, the comparison table, the chart files and the CLI flags `--compare`, `--compare-errors` and `--charts` in tests/unit/analysis/test_analysis_metrics.py, tests/unit/analysis/test_analysis_charts.py and tests/unit/analysis/test_analyze_cli.py
- [X] T008 [US2] Implement `compare`, `same_passengers`, `format_comparison` in src/analysis/metrics.py, the charts in src/analysis/charts.py (research R3), and the flags in src/analysis/cli.py

## Phase 5: User Story 3 - Run checker (P3)

**Goal**: the nine invariants from files (FR-011–FR-015).

- [X] T009 [US3] Write checker tests: a real simulator run passes; one broken file per rule 1, 2, 3, 4, 5, 6, 7, 9 fails exactly that rule; unknown IDs are warnings; rule 8 not checked; same-time rows in any order (research R5; data-model.md `RuleResult`, `CheckReport`) in tests/unit/analysis/test_checker.py
- [X] T010 [US3] Implement `check_run` and the rule functions in src/analysis/checker.py
- [X] T011 [US3] Write CLI tests (exit 0/1/2, output lines) in tests/unit/analysis/test_check_run_cli.py, then implement src/analysis/check_cli.py

## Phase 6: User Story 4 - Randomized runs and pipeline (P4)

**Goal**: T2 in the test suite (FR-016–FR-018).

- [X] T012 [US4] Write the random scenario builder in tests/invariants/scenarios.py (research R6), with a test that every built config passes `check_config`
- [X] T013 [US4] Write tests/invariants/test_invariants.py: 24 scenarios in CI (`INVARIANT_SCENARIOS` locally), smart and nearest, checked by `check_run`; every fourth also run twice (rule 8)
- [X] T014 [US4] Write tests/integration/test_pipeline.py: `generate` → `algo-server` → `simulate` → `check-run` → `analyze` through the console scripts

## Phase 7: Polish

- [X] T015 Timing test for SC-004 (one hour of `up_peak`: analyze and check under 5 s each) in tests/unit/analysis/test_checker.py
- [X] T016 [P] README: status 006, `analyze` and `check-run` sections; tests/README or testing-strategy layout note for tests/invariants
- [X] T017 Run quickstart.md by hand and record the results; run `scripts/test_all.sh`

## Dependencies

Setup → Foundational → US1 → US2. US3 needs only Foundational (run loading). US4 needs US3.
Polish comes last.

## Implementation Strategy

MVP = US1 (metrics). Then US2, US3, US4, with a commit after each story.
