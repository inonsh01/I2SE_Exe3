---
description: "Task list for feature 001 Core Foundation"
---

# Tasks: Core Foundation

**Input**: Design documents from `specs/001-core-foundation/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required. Constitution principle V (test-first) and decision T1 mandate TDD. Every test
task MUST be written first and MUST fail before its implementation task starts.

**Organization**: Tasks are grouped by user story. Each story can be implemented and tested on its
own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: The user story the task belongs to (US1–US4)

## Path Conventions

Single project with a `src/` layout at the repository root ([plan.md](plan.md) "Project
Structure"). Shared-core tests in `tests/unit/core/` use the MicroPython-compatible style from
[research.md R5](research.md#r5-running-shared-tests-on-micropython): plain `test_*` functions with
`assert`, no pytest fixtures, no `parametrize`, no `pytest.approx`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Make the project installable and the test runners usable.

- [X] T001 Create `pyproject.toml` at the repository root. It needs a `src/` layout with packages
  `elevator_core` and `contract_io`, `requires-python = ">=3.11"`, runtime dependency `jsonschema`,
  extra `[dev]` with `pytest`, and `[tool.pytest.ini_options]` with `testpaths = ["tests"]`
  (research R1).
- [X] T002 [P] Create empty package files `src/elevator_core/__init__.py` and
  `src/contract_io/__init__.py`. Each needs a one-line docstring stating its role and whether it is
  shared (MicroPython) or PC only.
- [X] T003 [P] Create the test layout from the testing strategy:
  - `tests/unit/core/`, `tests/unit/contract_io/`, `tests/golden/`, `tests/fixtures/`, each with an
    empty `__init__.py` where pytest needs it.
  - Placeholder folders `tests/vectors/`, `tests/integration/`, `tests/invariants/`,
    `tests/hardware/`, each with a `README.md` naming the feature that fills it.
- [X] T004 [P] Create `tests/unit/core/helpers.py` with `approx(a, b, eps=0.001)`, which returns
  `abs(a - b) <= eps`. Use only MicroPython-compatible code (research R6).
- [X] T005 [P] Create `tests/mpy_runner.py`. It must run on MicroPython and CPython:
  - Insert `src` and `tests/unit/core` into `sys.path`.
  - Import every module listed in a `MODULES` list (start with `test_spec`, `test_motion`,
    `test_look_queue`, `test_protocol`, each added when its file is written). Any import error is
    reported as `FAIL`, so an unsupported import cannot pass silently.
  - Call each module's `test_*` functions, print `PASS name` or `FAIL name: error`, and exit with a
    non-zero status on any failure (research R5).
- [X] T006 [P] Create the executable `scripts/test_all.sh`. It runs `pytest` and then
  `micropython tests/mpy_runner.py`, stops at the first failure, and prints a clear message if
  `micropython` is not installed (FR-024, research R10).
- [X] T007 Install with `pip install -e ".[dev]"` and confirm that `pytest` starts and collects zero
  tests without errors (depends on T001–T006).

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Pieces used by more than one story.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T008 [P] Write failing tests for `floors_from_contract` in `tests/unit/core/test_floors.py`
  (MicroPython style):
  - Range `{"min": -2, "max": 3}` → `{-2, …, 3}`.
  - Array `[0, 10, 11]` → those floors only.
  - Single-floor range.
  Add `test_floors` to `MODULES` in `tests/mpy_runner.py`. Covers FR-004 and
  data-model.md FloorSet.
- [X] T009 Implement `floors_from_contract(floors)` in `src/elevator_core/rules.py` per
  [contracts/elevator-core-api.md](contracts/elevator-core-api.md) and data-model.md FloorSet. No
  validation here, because the core assumes valid input (depends on T008).
- [X] T010 [P] Implement `ContractError(Exception)` in `src/contract_io/errors.py` and export it from
  `src/contract_io/__init__.py` (data-model.md ContractError, FR-003).

**Checkpoint**: Foundation ready. User stories can start.

---

## Phase 3: User Story 1 - Read, write and validate contract files (Priority: P1) 🎯 MVP

**Goal**: Load configs, requests and outputs with schema and §13 checks. Write files in exact
contract format.

**Independent Test**: Quickstart scenarios 5 and 6. The example config loads, every broken fixture
is rejected with a message naming the problem, and requests and output files survive a round trip.

### Tests for User Story 1 ⚠️ (write first, must fail)

- [X] T011 [P] [US1] Create fixtures in `tests/fixtures/`:
  - `configs/` holds one broken copy of `contracts/example.config.json` per rule, each with a short
    comment in `tests/fixtures/README.md`:
    - `unknown_key.json` (an extra key `speed` in `elevators[0]`)
    - `missing_key.json`
    - `duplicate_id.json` (rule 1)
    - `elevator_floor_outside.json` (rule 2)
    - `initial_floor_not_served.json` (E2 `initial_floor` 5, rule 3)
    - `range_max_lt_min.json` (rule 4)
    - `boarding_min_gt_mean.json` (rule 5)
    - `lobby_outside.json` (rule 7)
  - `requests/` holds:
    - `valid.csv`
    - `header_only.csv`
    - `unsorted.csv`
    - `equal_time_wrong_order.csv`
    - `src_equals_dst.csv` (rule 6)
    - `no_elevator_serves.csv` (rule 6)
    - `bad_header.csv`
    - `duplicate_id.csv`
    - `crlf.csv` (Windows line endings)
- [X] T012 [P] [US1] Write failing tests in `tests/unit/contract_io/test_config.py`:
  - The example config is accepted, with 2 elevators and their floors available.
  - Each config fixture from T011 raises `ContractError` whose message contains the offending
    element: `speed`, `E1`, `E2` and `5`, and so on.
  - `check_config` on an in-memory dict behaves the same.
  Covers FR-001–FR-004, User Story 1 scenarios 1–3, SC-001.
- [X] T013 [P] [US1] Write failing tests in `tests/unit/contract_io/test_csv_files.py`:
  - `read_requests` accepts `valid.csv`, `header_only.csv` (empty list) and `crlf.csv`.
  - It rejects `unsorted.csv`, naming the first out-of-order row.
  - It rejects every other broken requests fixture.
  - A write-then-read round trip returns equal requests, with times written as 3 decimals (checked
    on the raw text).
  - `OutputCsvWriter` writes the exact header and rows. `read_output` reads them back and rejects
    an unknown event.
  Covers FR-005–FR-007, User Story 1 scenarios 4–5, SC-002.
- [X] T014 [P] [US1] Write failing tests in `tests/unit/contract_io/test_validation.py`.
  `validate_response` should accept a valid assignment and reject each of these with a message
  naming the elevator and the floor:
  - an unknown elevator
  - an elevator not serving `src`
  - an elevator not serving `dst`
  Covers FR-008, User Story 1 scenario 6.

### Implementation for User Story 1

- [X] T015 [US1] Implement `load_config(path)` and `check_config(config)` in
  `src/contract_io/config.py` (research R2, R3, [contracts/contract-io-api.md](contracts/contract-io-api.md)):
  - Load `contracts/elevator-contract.schema.json` in place, located relative to the repository.
  - Validate with `Draft202012Validator` and turn errors into readable paths.
  - Run one check function per rule 1, 2, 3, 4, 5 and 7, using `floors_from_contract`.
  - Rule 3 checks data-model.md ElevatorSpec.initial_floor against the elevator's floors.
  (depends on T009, T010, T012)
- [X] T016 [US1] Implement `REQUESTS_HEADER`, `read_requests(path, config)` and
  `write_requests(path, requests)` in `src/contract_io/csv_files.py` (research R4):
  - Use the `csv` module with exact header checks.
  - Parse types and enforce sort order by (time, request_id) and unique IDs.
  - Apply rule 6 per row, with messages that name the row number and request ID.
  - Write times with `f"{t:.3f}"`.
  (depends on T013, T015)
- [X] T017 [US1] Implement `OUTPUT_HEADER`, `EVENTS`, `OutputCsvWriter` (with context-manager
  support) and `read_output(path)` in `src/contract_io/csv_files.py` (FR-007; depends on T016,
  same file).
- [X] T018 [P] [US1] Implement `validate_response(response, request, config)` in
  `src/contract_io/validation.py` for rule 8 (depends on T010, T014).
- [X] T019 [US1] Export the public API from `src/contract_io/__init__.py`: `ContractError`,
  `load_config`, `check_config`, `read_requests`, `write_requests`, `OutputCsvWriter`,
  `read_output` and `validate_response`. Then run `pytest tests/unit/contract_io` until all tests
  are green (depends on T015–T018).

**Checkpoint**: User Story 1 works on its own. Quickstart scenarios 5 and 6 pass.

---

## Phase 4: User Story 2 - Shared elevator rules (Priority: P2)

**Goal**: The same spec, motion and LOOK-queue rules on CPython and MicroPython.

**Independent Test**: `pytest tests/unit/core tests/golden` and `micropython tests/mpy_runner.py`
are both green, with the hand-worked numbers from the spec.

### Tests for User Story 2 ⚠️ (write first, must fail)

- [X] T020 [P] [US2] Write failing tests in `tests/unit/core/test_spec.py` (MicroPython style;
  build the E1/E2 dicts inline, without file reading):
  - `ElevatorSpec.from_dict` maps every field of data-model.md ElevatorSpec, including `max_speed`
    and `acceleration` from the contract's long names.
  - `serves` is true and false for an array with gaps.
  Covers FR-009.
- [X] T021 [P] [US2] Write failing tests in `tests/unit/core/test_motion.py` (MicroPython style,
  `approx`):
  - Travel time for E1: 7 floors = 11.417 and 1 floor = 3.651.
  - `travel_time(0) == 0`, and both formulas agree at `d = v²/a`.
  - Position on 0→7 at 0, half the time and the full time is 0, 3.5 and 7; it is clamped before
    and after the trip; a downward trip gives the mirrored result.
  - Braking distance at top speed is 1.067.
  - `can_stop_at` while passing 4.0 at top speed on 0→10: false for floor 5, true for 6, false for
    a floor behind.
  Covers FR-010–FR-012 and User Story 2 scenarios 1–4.
- [X] T022 [P] [US2] Write failing tests in `tests/unit/core/test_look_queue.py` (MicroPython
  style). Cover User Story 2 scenarios 5–8 exactly, from floor 4 going up with `[7, 10]`:
  - 8→2 gives `[7, 10, 8, 2]`.
  - 5→9 gives `[5, 7, 9, 10]`.
  - 2→6 gives `[7, 10, 2, 6]`.
  - 7→9 gives `[7, 9, 10]`.
  Also cover:
  - An idle queue takes the direction toward `src`.
  - `pop` updates data-model.md LookQueue.direction through the state diagram (up → down → idle).
  - `as_list` returns a copy of data-model.md LookQueue.stops.
  - Negative floors work.
  Covers FR-013, FR-014 and SC-004.
- [X] T023 [P] [US2] Write a failing golden test in `tests/golden/test_contract_example_motion.py`.
  It loads `contracts/example.config.json` with `load_config`, builds E1 and asserts 7 floors =
  11.417 ± 0.001. It also documents that the full PICKUP 5.100 / DROPOFF 22.217 check is completed
  in the simulator feature (FR-021, SC-003).
- [X] T024 [US2] Add `test_spec`, `test_motion` and `test_look_queue` to `MODULES` in
  `tests/mpy_runner.py` (depends on T005).

### Implementation for User Story 2

- [X] T025 [US2] Implement `ElevatorSpec` (`from_dict`, the fields of data-model.md ElevatorSpec,
  `serves`) in `src/elevator_core/rules.py`. Use only the MicroPython subset (research R6;
  depends on T009, T020).
- [X] T026 [US2] Implement `MotionModel` in `src/elevator_core/rules.py` with these methods:
  - `travel_time`
  - `position_at`
  - `speed_at`
  - `braking_distance`
  - `can_stop_at`
  Use the trapezoid/triangle formulas, clamping and the `1e-9` tolerance from research R7
  (depends on T021, T025).
- [X] T027 [US2] Implement `UP`/`DOWN`/`IDLE` and `LookQueue` in `src/elevator_core/rules.py`:
  - Methods: `insert_trip`, `next_stop`, `pop`, `as_list`, `direction`, `direction_from`.
  - Fields and invariants follow data-model.md LookQueue.stops and LookQueue.direction.
  - Use the direction-aware pass algorithm and its check table from research R8 (D1).
  (depends on T022, T025)
- [X] T028 [US2] Run `pytest tests/unit/core tests/golden` and `micropython tests/mpy_runner.py`
  until both are green. Fix any MicroPython incompatibility in `src/elevator_core/rules.py`
  (depends on T023, T024, T026, T027).

**Checkpoint**: User Story 2 works on its own on both runtimes.

---

## Phase 5: User Story 3 - Exchange contract messages over a stream (Priority: P3)

**Goal**: Classification by shape, JSON-line framing, line reassembly, and a session that routes to
an `Allocator`.

**Independent Test**: `test_protocol` is green on both runtimes, using a stand-in allocator that
records calls.

### Tests for User Story 3 ⚠️ (write first, must fail)

- [X] T029 [P] [US3] Write failing tests in `tests/unit/core/test_protocol.py` (MicroPython style):
  - **Classification:** `classify` on the four shapes plus an unknown one.
  - **Framing:**
    - `encode` gives exactly one line ending in `\n`.
    - `decode(encode(m)) == m`.
    - `decode` raises `ValueError` on malformed JSON and on a JSON array.
  - **`LineBuffer` (data-model.md LineBuffer.pending):**
    - A message split into 3 chunks yields one line, after the last chunk.
    - A chunk holding 2 messages and half of a third yields 2 lines, then 1.
    - An empty chunk keeps the pending data.
    - `\r\n` is stripped.
    - Empty lines are dropped.
  - **`AlgorithmSession`** with a recording stand-in allocator:
    - A config, 2 states and a request produce calls in order, and only the request returns
      `{"request_id", "elevator_id"}`.
    - A malformed line and an unknown shape call data-model.md AlgorithmSession.on_error, return
      `None`, and later messages still work.
  - **`Allocator` base:** each method raises `NotImplementedError`.
  Covers FR-016–FR-020 and User Story 3 scenarios 1–5. Add `test_protocol` to `tests/mpy_runner.py`
  if it is missing.

### Implementation for User Story 3

- [X] T030 [P] [US3] Implement the `Allocator` base class in `src/elevator_core/allocation.py`, with
  `on_config`, `on_state` and `on_request` each raising `NotImplementedError` (data-model.md
  Allocator, research R6: no `abc`).
- [X] T031 [US3] Implement the constants `CONFIG`/`REQUEST`/`STATE`/`RESPONSE`/`UNKNOWN`, plus
  `classify`, `encode`, `decode` and `LineBuffer`, in `src/elevator_core/protocol.py` (research R9;
  depends on T029).
- [X] T032 [US3] Implement `AlgorithmSession(allocator, on_error=None)` with `handle(msg)` and
  `handle_line(line)` in `src/elevator_core/protocol.py`. Use the dispatch table in data-model.md
  AlgorithmSession. The default `on_error` prints (depends on T030, T031).
- [X] T033 [US3] Run `pytest tests/unit/core/test_protocol.py` and `micropython tests/mpy_runner.py`
  until both are green (depends on T032).

**Checkpoint**: User Story 3 works on its own on both runtimes.

---

## Phase 6: User Story 4 - Automated tests on every change (Priority: P4)

**Goal**: CI on every push to every branch, on PRs to `main`, and on manual trigger, on both
runtimes. One local command runs the same suites.

**Independent Test**: Quickstart scenarios 7 and 8.

- [ ] T034 [US4] Create `.github/workflows/tests.yml` (research R10, T4):
  - Triggers: `push` (all branches), `pull_request` (branches: `main`), `workflow_dispatch`.
  - Job `cpython`: `ubuntu-latest`, `actions/setup-python` 3.12, `pip install -e ".[dev]"`,
    `pytest`.
  - Job `micropython`: `ubuntu-latest`, `sudo apt-get update && sudo apt-get install -y micropython`,
    `micropython tests/mpy_runner.py`.
- [ ] T035 [US4] Run `scripts/test_all.sh` locally (install MicroPython with
  `brew install micropython` if needed). Confirm it runs both suites, exits 0, and finishes in under
  1 minute (FR-024, SC-007; depends on T019, T028, T033).
- [ ] T036 [US4] Write a temporary test in `tests/unit/core/test_mpy_guard.py` that uses a feature
  MicroPython lacks, for example `import dataclasses`. Confirm locally that
  `micropython tests/mpy_runner.py` fails, then delete the file. This proves User Story 4 scenario 3
  without pushing a broken commit.
- [ ] T037 [US4] After the user approves a push, check that GitHub shows a ✅ next to the commit
  within 5 minutes and that both jobs ran (quickstart scenario 7, SC-006). Scenario 8 (a
  deliberately failing commit) is done only if the user asks.

**Checkpoint**: All four stories are done, and CI guards every change.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T038 [P] Update `README.md`:
  - Status: feature 001 done.
  - Add a "Development" section with `pip install -e ".[dev]"`, `scripts/test_all.sh` and the CI
    badge for `tests.yml`.
  - Keep the links to the design docs valid.
- [ ] T039 [P] Check that every new source file references its design decisions in a module
  docstring (for example `rules.py` → D1, D8, D9, D11; `protocol.py` → D13, D14) per the
  constitution workflow.
- [ ] T040 Run every scenario in [quickstart.md](quickstart.md) except 7 and 8 (done in T037), and
  record the results in the completion report.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies.
- **Foundational (Phase 2)**: depends on Setup. Blocks all stories.
- **User Story 1 (Phase 3)**: depends on Foundational (`floors_from_contract`, `ContractError`).
- **User Story 2 (Phase 4)**: depends on Foundational. Its golden test T023 also uses `load_config`
  from US1. If US2 is done first, T023 waits for T019.
- **User Story 3 (Phase 5)**: depends only on Setup. It is independent of US1 and US2.
- **User Story 4 (Phase 6)**: the CI file (T034) can be written at any time. T035–T037 need the
  tests from US1–US3.
- **Polish (Phase 7)**: after all stories.

### Within Each Story

Tests → watch them fail → implementation → green on CPython (and MicroPython for the shared core).

### Same-file Sequencing

- `src/elevator_core/rules.py`: T009 → T025 → T026 → T027.
- `src/contract_io/csv_files.py`: T016 → T017.
- `src/elevator_core/protocol.py`: T031 → T032.
- `tests/mpy_runner.py`: T005 → T008 → T024 → T029.

### Parallel Opportunities

- Setup: T002–T006 together.
- Foundational: T008 and T010 together.
- US1 tests: T011–T014 together. Then T018 alongside T015–T017.
- US2 tests: T020–T023 together.
- US3: T029 and T030 together.
- US3 can run alongside US1 or US2, because it touches different files.

---

## Parallel Example: User Story 2

```bash
# Write all failing tests for User Story 2 together:
Task: "Spec tests in tests/unit/core/test_spec.py"
Task: "Motion tests in tests/unit/core/test_motion.py"
Task: "LOOK queue tests in tests/unit/core/test_look_queue.py"
Task: "Golden motion test in tests/golden/test_contract_example_motion.py"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 1 Setup, then Phase 2 Foundational.
2. Phase 3 (US1): contract files load, validate and round-trip.
3. **Stop and validate**: quickstart scenarios 5 and 6.

### Incremental Delivery

1. Setup + Foundational.
2. US1: contract I/O (MVP).
3. US2: elevator rules on both runtimes.
4. US3: protocol and session.
5. US4: CI and the one local command.
6. Polish.

Commit after each phase checkpoint, but only when the user asks.

---

## Notes

- [P] = different files and no unfinished dependency.
- The contract files in `contracts/` are read only and never edited (P1).
- The shared core imports only `math` and `json` (research R6).
- Allocation algorithms, vectors and the simulator are out of scope (feature 002 and later).
