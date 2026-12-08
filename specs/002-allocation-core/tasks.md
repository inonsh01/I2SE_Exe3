---
description: "Task list for feature 002 Allocation Core"
---

# Tasks: Allocation Core

**Input**: Design documents from `specs/002-allocation-core/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required. Constitution principle V and decision T1 mandate TDD. Every test task MUST be
written first and MUST fail before its implementation task starts.

**Organization**: Tasks are grouped by user story. Each story can be implemented and tested on its
own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: The user story the task belongs to (US1–US4)

## Path Conventions

- Shared code goes in `src/elevator_core/allocation.py`.
- Shared-core unit tests go in `tests/unit/core/`. They use the MicroPython-compatible style from
  001 research R5 (plain `test_*` functions, `assert`, `approx` from `helpers.py`) and are added to
  `MODULES` in `tests/mpy_runner.py` when written.
- `allocation.py` is a single file, so implementation tasks touching it run in sequence.

---

## Phase 1: Setup

- [X] T001 Create `tests/unit/core/alloc_fixtures.py` (MicroPython style, no file I/O). It provides:
  - `elevator(id, floors, initial_floor=0, max_persons=13, v=0.8, a=0.3, door_open=2.0,
    door_close=2.5, boarding_mean=1.2)`, which returns a contract Elevator dict.
  - `config(*elevators, floors=None)`, which returns a SimulationConfig dict with `seed` 1.
  - `state(elevator_id, time_s, floor, queue, persons=None)`.
  - `request(request_id, time_s, src, dst)`.
  - `EXAMPLE_E1`, a copy of the contract example's E1.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The per-elevator model skeleton that both algorithms use.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T002 Write failing tests in `tests/unit/core/test_elevator_model.py`, basic section:
  - A new `ElevatorModel(spec)` starts with `floor = spec.initial_floor`, `time = 0.0`, an empty
    queue, no passengers, and `persons = None`.
  - `sync(state)` replaces floor, time and queue, and infers direction per research R3 step 5.
    Check that `[5]` from floor 2 is up, `[1]` from 4 is down, `[4, 9]` from 4 is up, and `[]` is
    idle.
  - `sync` stores `persons` when present and keeps `None` when absent.
  Add `test_elevator_model` to `MODULES` in `tests/mpy_runner.py`. Fields are per data-model.md
  ElevatorModel.floor, ElevatorModel.time, ElevatorModel.queue and ElevatorModel.persons.
- [X] T003 Implement the `ElevatorModel` skeleton in `src/elevator_core/allocation.py`: `__init__`
  and the floor/time/queue/persons part of `sync`, with a direction-inference helper. It must use
  the MicroPython subset (001 R6). Depends on T002.

**Checkpoint**: Models can be built from the config and corrected by states.

---

## Phase 3: User Story 1 - Baseline: nearest elevator (Priority: P1) 🎯 MVP

**Goal**: A complete, pluggable baseline algorithm (A5).

**Independent Test**: `test_nearest.py` through `AlgorithmSession`, covering every spec scenario of
User Story 1.

### Tests for User Story 1 ⚠️

- [X] T004 [P] [US1] Write failing tests in `tests/unit/core/test_nearest.py`. Feed each scenario
  through `AlgorithmSession(NearestAllocator())`:
  - E1 at 2 and E2 at 9, request 3→8: answer E1.
  - E1 at 1 and E2 at 5, request 3→8 (equal distance): answer E1, by config order.
  - The contract example config, E1 at 0 and E2 at 10, request 3→12: answer E1 (only E1 serves 3).
  - Closest elevator with `persons = max_persons`: still chosen.
  - No state received yet: `initial_floor` is used.
  - A request no elevator serves: no reply, and `on_error` is called.
  - `on_request` before `on_config`: the session reports an error.
  - `ALGORITHMS["nearest"]` is `NearestAllocator`.
  Add `test_nearest` to `tests/mpy_runner.py`. Covers FR-001, FR-002 and FR-015.

### Implementation for User Story 1

- [X] T005 [US1] Implement `NearestAllocator` in `src/elevator_core/allocation.py`:
  - `on_config` builds one `ElevatorModel` per elevator in config order.
  - `on_state` syncs the matching model and ignores unknown ids.
  - `on_request` picks the minimum `|floor − src|` among elevators serving both floors, with ties
    by config order.
  - It raises `ValueError` if no elevator serves both floors, and `RuntimeError` before config.
  - Add `ALGORITHMS = {"nearest": NearestAllocator}`.
  Per [contracts/allocation-api.md](contracts/allocation-api.md). Depends on T003 and T004.
- [X] T006 [US1] Run `pytest tests/unit/core/test_nearest.py` and `micropython tests/mpy_runner.py`
  until both are green. Depends on T005.

**Checkpoint**: The baseline works on both runtimes.

---

## Phase 4: User Story 2 - Predicting an elevator's timeline (Priority: P2)

**Goal**: Track passengers per elevator and predict pickup and dropoff times with the simulator's
rules.

**Independent Test**: `test_timeline.py` and the passenger sections of `test_elevator_model.py`.

### Tests for User Story 2 ⚠️

- [X] T007 [P] [US2] Write failing tests in `tests/unit/core/test_timeline.py`:
  - **Contract example:** E1 idle at 0 at time 0, commit R1 0→7 at 3.10, and `timeline(3.10)`
    gives pickup 5.100 and dropoff 22.217 within 0.001 (SC-003).
  - **Start time:** a state time later than `now` starts the walk at the state time (FR-008).
  - **Exits before boarding:** at one stop, A on board leaving at 5 and B waiting at 5, both going
    up. B's pickup equals the doors-open time, and the next stop is delayed by 2 × mean boarding.
  - **Full at pickup:** capacity 2, two on board to 6, C waiting at 4. C is marked full, adds no
    boarding time, and still gets a dropoff at its `dst` doors-open time (research R4).
  - **Direction-aware boarding:** queue `[8, 10, 8, 2]`, with one passenger going up 8→10 and one
    going down 8→2. The up passenger's pickup is at the first visit to 8 and the down passenger's
    at the second.
  - **Idle at the pickup floor:** the doors open at `now`, and pickup = `now + door_open_s` (D19).
  - `request_ids()` keeps commit order.
  Add `test_timeline` to `tests/mpy_runner.py`. Covers FR-006–FR-008.
- [X] T008 [P] [US2] Extend `tests/unit/core/test_elevator_model.py` with a passenger section. It
  covers FR-003–FR-005 and data-model.md AssignedPassenger.status, AssignedPassenger.direction and
  ElevatorModel.passengers:
  - **Commit:** inserts the trip via `LookQueue.insert_trip` and adds a waiting passenger.
  - **`with_request` returns a copy:** the copy has the extra stops and passenger, and the original
    queue, passengers and timeline are unchanged (spec User Story 2 scenario 4).
  - **Sync, served-stops table (research R3):** each row of the check table:
    - A stays waiting.
    - A boards at 8.
    - B boards and C does not.
  - **Sync, timing:** boarders get `pickup_time = state.time_s`. On-board passengers are removed
    when their `dst` is served.
  - **Sync, persons correction:** the most recently boarded are removed when `persons` is lower.
  - **Sync, stale passengers:** a waiting passenger whose `src` left the queue is removed.
  - **Sync, fallback path:** when the reported queue is not a suffix of the old one, the
    multiset-difference rule is used.
  - **`on_board_count()`:** returns `persons` when known, otherwise its own count.

### Implementation for User Story 2

- [X] T009 [US2] Implement `AssignedPassenger` (`from_request`, fields per data-model.md
  AssignedPassenger), and add `ElevatorModel.commit`, `ElevatorModel.with_request` (hand-written
  copy, research R6) and `ElevatorModel.on_board_count` in `src/elevator_core/allocation.py`.
  Depends on T008.
- [X] T010 [US2] Complete `ElevatorModel.sync` with research R3 steps 1–4 in
  `src/elevator_core/allocation.py`:
  - served stops by suffix match, with the multiset fallback
  - exits, then direction-aware boarding
  - the persons correction
  - removal of stale passengers
  Depends on T009.
- [X] T011 [US2] Implement `Timeline` (`pickup_time`, `dropoff_time`, `is_full_at_pickup`,
  `request_ids`) and `ElevatorModel.timeline(now)`, following the research R4 walk, in
  `src/elevator_core/allocation.py`. Use `MotionModel.travel_time`, door times, mean boarding,
  exits before boarding, leaving-direction checks, and full-at-pickup handling. Depends on T007 and
  T010.
- [X] T012 [US2] Run `pytest tests/unit/core` and `micropython tests/mpy_runner.py` until both are
  green. Depends on T011.

**Checkpoint**: Predictions match hand calculations on both runtimes.

---

## Phase 5: User Story 3 - Smart allocation by marginal cost (Priority: P3)

**Goal**: The main algorithm (A1–A4) with its parameters and switches.

**Independent Test**: `test_cost.py` and `test_smart.py` through `AlgorithmSession`.

### Tests for User Story 3 ⚠️

- [X] T013 [P] [US3] Write failing tests in `tests/unit/core/test_cost.py`:
  - `passenger_cost(3.1, 5.1, 22.217)` = 19.117 + 4/120 with priority on, and 19.117 with it off.
  - A custom `wait_scale` changes only the second term.
  - `total(timeline, passengers)` sums over every passenger.
  Add `test_cost` to `tests/mpy_runner.py`. Covers FR-009, per data-model.md
  CostFunction.wait_scale and CostFunction.use_priority.
- [X] T014 [P] [US3] Write failing tests in `tests/unit/core/test_smart.py`. Build every scenario
  from `alloc_fixtures` with **hand-checked numbers written in a comment** above each test, and run
  each through `AlgorithmSession`:
  - **Worked example (allocation-method §3):** E1 empty and far, E2 near with 6 on board to 15. The
    smart algorithm picks E1, while `NearestAllocator` on the same messages picks E2 (SC-004).
  - **Priority:** one passenger has waited long, one has just arrived. With priority on, the
    algorithm protects the long-waiting one. With `use_priority=False`, it picks the smaller plain
    delay.
  - **Capacity:**
    - The closest elevator is full at `src` and E2 is chosen.
    - With `use_capacity=False`, the full elevator can win.
    - When all elevators are full, the cheapest is chosen.
  - **Tie:** two symmetric elevators whose marginal costs differ by under 0.01. The first in config
    wins.
  - **Commit:** after a choice, the next request's `last_decision` reflects the earlier passenger
    on that elevator.
  - **Unanswerable request:** no reply, and `on_error` is called.
  - **Parameters:** constructor defaults are `wait_scale` 120, `tie_tolerance` 0.01 and both
    switches on (data-model.md SmartAllocator parameters). `ALGORITHMS["smart"]` is
    `SmartAllocator`.
  Add `test_smart` to `tests/mpy_runner.py`. Covers FR-010–FR-016.
- [X] T015 [P] [US3] Write a failing performance test in
  `tests/unit/test_allocation_performance.py` (pytest only). Set up 4 elevators with 20 committed
  passengers each, then time one `on_request`. Assert that the best of 3 runs is under 50 ms
  (SC-005, research R9).

### Implementation for User Story 3

- [X] T016 [US3] Implement `CostFunction` in `src/elevator_core/allocation.py` (`passenger_cost`,
  `total`). Depends on T013.
- [X] T017 [US3] Implement `SmartAllocator(wait_scale, tie_tolerance, use_priority, use_capacity)`
  in `src/elevator_core/allocation.py`, per research R5:
  - `on_config` / `on_state` work like `NearestAllocator`.
  - `on_request` computes, per serving elevator, `before` and `after` with the same `now`, the
    marginal cost and the full flag.
  - It filters out full elevators with an all-full fallback, then picks the minimum with the
    tolerance tie rule in config order.
  - It commits the request, sets `last_decision`, and raises `ValueError` or `RuntimeError` like
    the baseline.
  - Register it in `ALGORITHMS`.
  Depends on T011, T014 and T016.
- [X] T018 [US3] Run `pytest` and `micropython tests/mpy_runner.py` until both are green, including
  the performance test. Depends on T015 and T017.

**Checkpoint**: Both algorithms work on both runtimes.

---

## Phase 6: User Story 4 - Shared scenarios on both runtimes (Priority: P4)

**Goal**: Vectors (T3) that prove the PC and the microcontroller make identical decisions.

**Independent Test**: Quickstart scenarios 3, 6 and 7.

### Tests and runners for User Story 4 ⚠️

- [X] T019 [US4] Implement `tests/vectors/vector_runner.py` with
  `run_vector(vector) → list of mismatch strings`, using the MicroPython subset:
  - Build `ALGORITHMS[vector["algorithm"]](**vector["params"])`.
  - Feed each message through `AlgorithmSession.handle_line(encode(msg))`, collecting replies and
    errors.
  - Compare the replies with `expected` in order, and report count mismatches.
  Message format: `request <id> expected <E> got <E'>`. Fields are per data-model.md Vector and
  [contracts/vector-format.md](contracts/vector-format.md).
- [X] T020 [P] [US4] Implement `tests/vectors/run_vectors.py` (MicroPython and CPython):
  - Insert `src` and `tests/vectors` into `sys.path`.
  - List `*.json` in `tests/vectors/` in sorted order.
  - Print `PASS name` or `FAIL name: …` for each, and exit non-zero on any failure.
  - Exit non-zero if no vector is found.
  Depends on T019.
- [X] T021 [P] [US4] Implement `tests/vectors/test_vectors.py` (pytest):
  - One test per vector file, asserting that `run_vector` returns no mismatches.
  - One test per file validating every `messages` entry against the contract schema with
    `contract_io`. The config goes through `check_config`; the other message kinds use the
    schema's `$defs`.
  - One test asserting that names are unique.
  Depends on T019.
- [X] T022 [US4] Write the hand-verified vectors in `tests/vectors/`. The numbers must equal the
  scenarios already proven in T004, T007 and T014, and each `description` gives the hand reasoning:
  - `nearest-basic.json`
  - `nearest-tie.json`
  - `nearest-served-floors.json`
  - `nearest-ignores-full.json`
  - `smart-contract-example.json` (single request on the example config, which goes to E1)
  - `smart-worked-example.json`
  - `smart-priority-on.json`
  - `smart-priority-off.json`
  - `smart-capacity-excluded.json`
  - `smart-capacity-off.json`
  - `smart-all-full.json`
  - `smart-tie.json`
  This covers FR-017, FR-018 and FR-020: no cost gap may fall within 0.005–0.015 except the
  deliberate `smart-tie` gap, which must be under 0.005. Depends on T020 and T021.
- [X] T023 [US4] Implement `tests/vectors/record_scenario.py`, a CPython-only tool following
  research R8:
  - Seeded random requests, at least 30 over 600 s.
  - The 4-elevator config.
  - Self-simulated states built by popping stops whose predicted doors-open time has passed, with
    `persons`.
  - Run `SmartAllocator` and check the near-tie margin with `last_decision`.
  - Write `recorded-smart-30.json` and `recorded-nearest-30.json`.
  - Add a `--check` flag that re-records in memory and fails on any difference from the committed
    files.
  Depends on T017 and T019.
- [X] T024 [US4] Run `python tests/vectors/record_scenario.py` and review the output, checking that
  assignments are spread across elevators and that no request is unanswered. Commit the two
  recorded vectors (FR-019). Then confirm that `--check` passes. Depends on T023.
- [X] T025 [US4] Replace the placeholder `tests/vectors/README.md` with real content:
  - what a vector is
  - the file naming rules
  - how to run on each runtime
  - how and when to re-record, including that a diff in `expected` must be explained in the commit
  Depends on T022 and T024.
- [X] T026 [US4] Add `micropython tests/vectors/run_vectors.py` as a step in the `micropython` job of
  `.github/workflows/tests.yml`, and as a step in `scripts/test_all.sh` (FR-022). Depends on T020.
- [X] T027 [US4] Edit one `expected` elevator in a copy of a vector. Confirm that both
  `micropython tests/vectors/run_vectors.py` and `pytest tests/vectors` fail, naming the vector and
  the request (SC-006). Then delete the copy. Depends on T022 and T026.

**Checkpoint**: Vectors pass identically on both runtimes and guard every change.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T028 [P] Check that the `src/elevator_core/allocation.py` module docstring references A1–A5,
  D1, D5–D9, D19 and research R3/R4, and that each class has a one-line docstring.
- [X] T029 [P] Update `README.md`:
  - Status: feature 002 done.
  - Testing section: drop "planned" from the vector command.
  - Add `specs/002-allocation-core` to the layout row.
- [X] T030 Run every scenario in [quickstart.md](quickstart.md) except 8 (push), and record the
  results in the completion report.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)** → **Foundational (Phase 2)** → stories.
- **US1** needs only Foundational.
- **US2** needs Foundational. It is independent of US1, but both edit `allocation.py`, so they run
  in sequence.
- **US3** needs US2 (timelines).
- **US4** needs US1 and US3 for the algorithms. The runner tasks T019–T021 can start once US1 is
  done.
- **Polish** comes after everything.

### Same-file Sequencing

- `src/elevator_core/allocation.py`: T003 → T005 → T009 → T010 → T011 → T016 → T017.
- `tests/unit/core/test_elevator_model.py`: T002 → T008.
- `tests/mpy_runner.py`: each test-writing task appends its module, in task order.

### Parallel Opportunities

- T004 (US1 tests) alongside T007 and T008 (US2 tests).
- T013, T014 and T015 (US3 tests) together.
- T020 and T021 together after T019.
- T028 and T029 together.

---

## Parallel Example: User Story 3

```bash
Task: "Cost tests in tests/unit/core/test_cost.py"
Task: "Smart allocation tests in tests/unit/core/test_smart.py"
Task: "Performance test in tests/unit/test_allocation_performance.py"
```

---

## Implementation Strategy

### MVP First

1. Setup and Foundational.
2. US1, the baseline. A real algorithm then runs end to end through the session.
3. **Stop and validate:** `test_nearest` passes on both runtimes.

### Incremental Delivery

1. US1: baseline.
2. US2: predictions.
3. US3: the smart algorithm.
4. US4: vectors and CI.
5. Polish.

Commit at each phase checkpoint (the user asked for commits between steps). Push only when asked.

---

## Notes

- The contract files in `contracts/` are read only (P1).
- `allocation.py` must stay importable on MicroPython. Run `micropython tests/mpy_runner.py` after
  every implementation task.
- The TCP server, the simulator and the ESP32 firmware are out of scope.
