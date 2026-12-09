---
description: "Task list for feature 005 Simulator"
---

# Tasks: Simulator

**Input**: Design documents from `specs/005-simulator/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required (principle V, T1). Every test task is written first and must fail before its
implementation task.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: The user story the task belongs to (US1–US4)

## Path Conventions

- Code goes in `src/simulator/`, unit tests in `tests/unit/simulator/` (pytest), and TCP tests in
  `tests/integration/`.
- Test modules are prefixed `test_sim_*` or `test_simulate_*` (plan: basename clashes).
- Times are compared within 0.001 (D18).

---

## Phase 1: Setup

- [X] T001 Create the `src/simulator/` skeleton (all modules from the plan, docstrings only). Add
  `simulate = "simulator.cli:main"` to `[project.scripts]` in `pyproject.toml`, then reinstall.
- [X] T002 [P] Create `tests/unit/simulator/sim_fixtures.py`:
  - `EXAMPLE`: the contract example config.
  - `example(std=None)`: a deep copy, with every elevator's boarding `std` set when given.
  - `one_elevator(floors=(0, 10), max_persons=13, std=0.0, initial_floor=0)`: a one-elevator
    building with E1's motion values.
  - `RecordingSink`: records `rows`, `retries` and `states` (the `to_state` dicts).
  - `drive(elevator, sink, events, until=None)`: runs a small local event loop over the
    elevator's handlers, for elevator-only tests.

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T003 Write failing tests in `tests/unit/simulator/test_sim_basics.py`:
  - **EventQueue:** pops by time, equal times in scheduling order, and `is_empty`.
  - **Trip:** `from_request`, `as_request` (contract keys only), and
    `make_retry(10.0)` → `R5-2` with `original_id` `R5`, `attempt` 2 and request time 10.0. A retry
    of that → `R5-3`. `direction` is set.
  - **Kinematics** for E1 (v 0.8, a 0.3):
    - `time_to_cover(motion, 7, 7)` = 11.417;
    - `time_to_cover(motion, d, x)` inverts `motion.position_at` for trapezoid and triangle trips
      (several `x`);
    - `first_stoppable_floor` at rest is the next floor. At full speed going up from 0 to 10 at
      t = 5 s it is the first floor ≥ position + 1.067. It is never beyond the target.
  - **Import check:** no module in `src/simulator` imports `elevator_core.allocation` (parse the
    source with `ast`).

  Fields follow data-model.md Trip.request_id, Trip.original_id, Trip.attempt and
  Trip.request_time.
- [X] T004 Implement `events.py`, `trip.py` and `kinematics.py` per research R2 and R4 and
  data-model.md Events and Trip. `T003` must pass.

---

## Phase 3: User Story 1 - Simulate a request file against an algorithm (Priority: P1) 🎯 MVP

**Goal**: a complete run with the in-process link that writes a contract `output.csv`.

**Independent Test**: the golden example and a generated run.

- [X] T005 [US1] Write failing tests in `tests/unit/simulator/test_sim_elevator.py`, basic
  section (std 0):
  - **Golden:** E1 idle at 0. `assign(R1 0→7, 3.1)` gives a `PICKUP` row at 5.100 and a `DROPOFF`
    row at 22.217 (floor 7), and E1 ends idle at floor 7 with an empty queue (D6, SC-001).
  - **Idle away from src:** E1 idle at 0, `R1 5→2` at 0.0. It arrives at 5 at
    `travel_time(5)`, `PICKUP` = that + 2.0, and passes floors 1–4 with a state report each.
  - **Stop sequence:** two passengers exiting and one boarding at one stop. The doors close at
    doors-open + 1.2 × 3, and the closing starts 2.5 s before the next departure (D7).
  - **Queue timing (D20):** while the doors are open at X, the reported queue starts with X. The
    report when the doors start closing no longer has X and has the final `persons`.
  - **State fields:** `to_state` has `elevator_id`, `time_s`, `floor`, `queue`, `persons`, and
    `load_kg` = persons × 1000/13.
- [X] T006 [US1] Implement `SimElevator` in `src/simulator/elevator.py` (phases, assign for the
  idle and moving cases, arrive, doors open/close, passenger done, floor passes, `to_state`), per
  research R3–R6 and data-model.md SimElevator.queue, SimElevator.on_board and SimElevator.phase.
  Implement the boarding draw (research R5). `T005` must pass.
- [X] T007 [US1] Write failing tests in `tests/unit/simulator/test_sim_run.py`:
  - **Golden run:** `Simulation(example(std=0), [R1], InProcessAlgorithmLink(SmartAllocator()),
    out, err).run()` writes exactly the three rows `R1,3.100,0,7,E1,ASSIGN,0`,
    `R1,5.100,0,7,E1,PICKUP,0` and `R1,22.217,0,7,E1,DROPOFF,7`. `errors.log` has only its header.
  - **Determinism:** a generated 600 s `up_peak` file, run twice, gives byte-identical
    `output.csv` (SC-003).
  - **Completeness, ordering, capacity** for each pattern (300 s, generated) with smart and with
    nearest:
    - every request has 3 rows, or a retry chain ending in 3 rows (SC-002);
    - `ASSIGN` ≤ `PICKUP` ≤ `DROPOFF` (SC-005);
    - the rows are in time order;
    - `read_output` accepts the file;
    - replaying the PICKUP/DROPOFF rows never puts more than `max_persons` in an elevator.
  - **Header only:** no rows, and the result shows 0 requests.
  - `summary_lines()` holds the counts and the latency line.
- [X] T008 [US1] Implement `records.py` (OutputWriter, ErrorLog), `links.py`
  (InProcessAlgorithmLink and the AlgorithmLink base), and `simulation.py` (Simulation,
  SimulationResult), per research R7–R9 and data-model.md. `T007` must pass.

**Checkpoint**: MVP. Complete in-process runs with a contract `output.csv`.

---

## Phase 4: User Story 2 - Elevators follow the fixed rules (Priority: P2)

**Goal**: every rule in D1, D4, D7, D8, D19 and D20 is pinned by a test.

- [X] T009 [US2] Write failing tests in `tests/unit/simulator/test_sim_elevator.py`, rules
  section:
  - **Direction-aware (D1):** E1 going up from 4 with queue `[7, 10]`; assign 8→2. The queue becomes
    `[7, 10, 8, 2]`, the passenger does not board at 8 on the way up, and `PICKUP` happens on the
    way down.
  - **Capacity and retry (D4):** `max_persons` 2, three passengers at floor 0. Two board, and the
    third gets one `retry` at the moment the doors start closing, with status `retried`. The
    orphan destination stays in the queue, and the elevator still stops there (D20).
  - **Joining open doors (D19, D20):** while the doors are open at 0 (transfer in progress), assign
    0→5. They board in this stop, with `PICKUP` = assignment time. Assign 0→ −1 (the opposite
    direction): they wait for a later pass.
  - **Reopen (D20):** during closing at 0, assign 0→5 (not full). After `DoorsClosed`, it arrives
    at 0 at once and opens again, with `PICKUP` = closed time + 2.0.
  - **Full at own floor (D20):** `max_persons` 1 with 1 on board, during closing at 0; assign 0→5.
    The queue does not start with 0. The pickup at 0 is on a later pass.
  - **Joining a trip in progress (D8):**
    - E1 departs 0 → 10 at t 0. At t 2 (still slow), assign 3→6. The elevator re-targets to 3 and
      arrives at `travel_time(3)`.
    - At t 7 (fast, braking distance > 1), assign a pickup 1 floor ahead of the position. It goes
      on a later pass, and the elevator still arrives at 10 at `travel_time(10)`.
    - Stale motion events are ignored.
  - **Boarding draw (D2):** with std 0.3 and seed 42, the drawn times are ≥ `min`, the same seed
    gives the same times, and a passenger's exit takes their own boarding time.
- [X] T010 [US2] Complete `SimElevator` so that `T009` passes: the open/opening/closing cases of
  `assign`, the full-at-own-floor rule, re-targeting with tokens, and the blocked/retry handling.

**Checkpoint**: every rule is covered.

---

## Phase 5: User Story 3 - Algorithm failures do not break the run (Priority: P3)

- [X] T011 [P] [US3] Write failing tests in `tests/unit/simulator/test_sim_failures.py`, with fake
  links and allocators:
  - **Unknown elevator / not serving both floors:** the request is in `errors.log` with a reason
    citing rule 8, it is not in `output.csv`, and the run continues and answers later requests.
  - **Timeout:** a link whose `request` returns `None` with `last_error` "timeout …". It is
    logged the same way.
  - **Abort rules:**
    - 10 consecutive failures stop the run, with `aborted` mentioning "10 consecutive", and the
      rows already written are kept;
    - a failure pattern of 2 good + 3 bad repeated stops when more than 50% failed after 20
      requests;
    - 9 consecutive failures followed by a success do not stop the run.
  - **Clock pause:** a link that sleeps 50 ms per request gives the same `output.csv` as one that
    does not (FR-015).
  - `errors.log` follows [contracts/errors-log.md](contracts/errors-log.md).
- [X] T012 [US3] Implement the failure handling in `simulation.py` and `records.py` (validation
  with `validate_response`, ErrorLog counters, the abort rule). `T011` must pass.
- [ ] T013 [US3] Write failing tests in `tests/integration/test_simulate_tcp.py`, links section:
  - **TCP equals in-process:** a 600 s `up_peak` run through `TcpAlgorithmLink` to
    `running_server(SmartAllocator)` gives byte-identical `output.csv` to the in-process run
    (SC-003). The same holds for `NearestAllocator`.
  - **Slow server:** a raw socket server that answers every 3rd request after 0.5 s, with
    `timeout_s=0.2`. Those requests are logged as timeouts, and the late replies are never used for
    later requests (FR-013).
  - **Wrong server:** a server that replies `E9`. Every request is logged, and the run aborts after
    10.
  - **Disconnecting server:** a server that closes after 5 requests. The rest fail at once, and
    the run aborts.
  - `TcpAlgorithmLink` to a closed port raises `OSError`.
- [ ] T014 [US3] Implement `TcpAlgorithmLink` and `parse_address` in `src/simulator/links.py` per
  research R7. `T013` must pass.

---

## Phase 6: User Story 4 - Command-line use (Priority: P4)

- [ ] T015 [P] [US4] Write failing tests in `tests/unit/simulator/test_simulate_cli.py`:
  - A full run through `main` against `running_server` (import `server_fixtures` via
    `sys.path`). Exit code 0, the files are written, and three summary lines are printed.
  - The default `--out`/`--errors` names land in the current folder (`monkeypatch.chdir`).
  - An invalid config → exit code 2 with the rule message, and no connection is tried.
    An invalid request file → exit code 2. `--algo nope` → exit code 2.
  - A closed port → exit code 1 with `cannot connect`.
  - An aborting server → exit code 1 with `run aborted`.
  - `python -m simulator --help` exits with code 0.
- [ ] T016 [US4] Implement `src/simulator/cli.py` and `__main__.py` per research R9. `T015` must
  pass.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T017 Add the SC-004 timing test to `tests/integration/test_simulate_tcp.py`: one hour of
  `up_peak` on the example (generated) over TCP with smart, in under 15 s. Also check that it has
  no failures and is complete.
- [ ] T018 [P] Update `README.md`: the status (005 done), the simulator usage section, and the
  `generate → algo-server → simulate` pipeline. Update `tests/integration/README.md`.
- [ ] T019 Run [quickstart.md](quickstart.md) by hand and `scripts/test_all.sh`. Record the real
  numbers.

---

## Dependencies & Execution Order

- Setup → Foundational → US1 → US2 (same elevator module) → US3 → US4 → Polish.
- `T011` and `T015` (test files) can be written early, in parallel with other work.

## Implementation Strategy

1. **MVP:** Phases 1–3 give a golden-correct, complete in-process run. Commit.
2. Then the rules (US2), failures and TCP (US3), the CLI (US4), and polish, committing after each.
3. Push and open a PR.
