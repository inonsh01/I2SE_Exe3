# Feature Specification: Simulator

**Feature Branch**: `005-simulator`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: "Discrete-event building simulator (feature 005), PC only: reads a contract config.json and requests.csv, talks to any contract-compliant algorithm over TCP (--algo host:port), operates the elevators by the fixed rules (motion D8, doors and stop sequence D6/D7, LOOK with direction-aware pickups D1, capacity D5, retries D4, boarding times D2), pauses the clock while waiting for the algorithm, writes output.csv and errors.log, handles timeouts/invalid responses and the abort rule (D10), and reports a run summary. CLI simulate --config --requests --algo [--out] [--errors]. Golden test: the contract example gives PICKUP 5.100 and DROPOFF 22.217."

**Design sources**: [`decisions.md`](../../docs/design/decisions.md) (P1–P4, D1, D2, D4–D10, D13,
D17–D19, and the new D20), [`architecture.md`](../../docs/design/architecture.md) §4–§5,
[`low-level-design.md`](../../docs/design/low-level-design.md) §2,
[`testing-strategy.md`](../../docs/design/testing-strategy.md) §2.4, constitution principles I–III.

## User Scenarios & Testing *(mandatory)*

The users are the person running experiments (simulating the same requests against different
algorithms), other teams (who bring their own contract files or their own algorithm), and the
analysis and GUI features (006, 007), which read `output.csv`.

### User Story 1 - Simulate a request file against an algorithm (Priority: P1)

A user runs the simulator with a building, a request file and an algorithm address. Every
passenger is assigned, picked up and dropped off, and the run is written to `output.csv` in the
contract format.

**Why this priority**: assignment items 8 and 10. This is the core of the system: everything
else (analysis, GUI, conclusions) reads its output.

**Independent Test**: run the contract example request against the smart algorithm and compare
`output.csv` with the contract's expected rows; run a generated hour and check that every request
is completed.

**Acceptance Scenarios**:

1. **Given** the contract example config with boarding standard deviation 0 and the request
   `R1, 3.10, 0 → 7`, **When** it is simulated with the smart algorithm, **Then** `output.csv`
   holds `ASSIGN` at 3.100, `PICKUP` at 5.100 at floor 0, and `DROPOFF` at 22.217 at floor 7, all
   on `E1` (D6).
2. **Given** any valid request file, **When** the run ends normally, **Then** every request has
   `ASSIGN`, `PICKUP` and `DROPOFF` rows, or a completed retry chain (D4), or an entry in
   `errors.log` (D10).
3. **Given** the same config, requests and algorithm, **When** the simulator runs twice, **Then**
   both `output.csv` files are byte-identical (principle III).
4. **Given** a run, **When** `output.csv` is read with the contract reader from feature 001,
   **Then** it is accepted, every time has 3 decimals, and the rows are in time order.
5. **Given** a run, **When** it ends, **Then** a summary is printed: requests, retries (full
   arrivals), failed requests, and the algorithm's response time (min / average / max in ms).

---

### User Story 2 - Elevators follow the fixed rules (Priority: P2)

The simulated elevators move, stop and carry passengers exactly by the documented rules, so the
results depend only on the algorithm's choices (P2, D1).

**Why this priority**: fair comparison requires that the simulator makes no decisions and that
its rules match what every algorithm can predict.

**Independent Test**: drive single elevators through small scenarios and check every time and
every state against hand calculations.

**Acceptance Scenarios**:

1. **Given** an idle elevator already at the pickup floor, **When** a passenger is assigned to it,
   **Then** the doors open at once (`PICKUP` = assignment + `door_open_s`, D19).
2. **Given** a stop with passengers leaving and boarding, **Then** all leave first, then boarders
   enter one at a time while there is room. Each takes their own boarding time (drawn when they
   board, reused when they leave, D2), and the doors close after the last one (D7).
3. **Given** an elevator going up, **When** a passenger waiting at a floor ahead wants to go down,
   **Then** they do not board on the way up. They are picked up on a pass going down (D1).
4. **Given** a moving elevator, **When** a new stop ahead is assigned, **Then** it joins the
   current trip only if the elevator can still brake for it. Otherwise it is served on a later
   pass (D8). The arrival time at a joined stop follows the motion formula from the trip's start.
5. **Given** an elevator that is full, **When** a passenger cannot board, **Then** they are not
   picked up, and a retry request `R5-2` (then `R5-3`, …) goes to the algorithm when the doors
   start closing (D4, D7). The full arrival is counted.
6. **Given** a passenger assigned while their elevator stands at their floor with the doors open
   and will leave in their direction, **Then** they board at once (D19), and their `PICKUP` time is
   the assignment time.
7. **Given** an elevator moving between stops, **Then** it reports its state when it passes each
   floor, when it stops, and when its queue changes, and all elevators are reported before every
   request (D9). Each report has the current floor (the last floor passed while moving), the queue,
   `persons`, and `load_kg = persons × max_weight_kg / max_persons` (D5).

---

### User Story 3 - Algorithm failures do not break the run (Priority: P3)

A slow, wrong or disconnected algorithm costs only the affected requests, and a run that is
clearly broken stops with a clear message.

**Why this priority**: one failing request must not stop a run (principle II, D10), and the ESP32
can disconnect during a demo.

**Independent Test**: run against algorithms that answer late, answer with a wrong elevator, or
disconnect, and check `errors.log`, `output.csv` and the exit status.

**Acceptance Scenarios**:

1. **Given** an algorithm that does not answer within 5 s, **Then** the request is written to
   `errors.log` with its ID, time and reason, is not written to `output.csv`, and the run continues
   (D10).
2. **Given** a response with an unknown elevator, or an elevator that does not serve both floors
   (contract §13 rule 8), **Then** it is handled exactly like a timeout.
3. **Given** a reply that arrives after its timeout, **Then** it is ignored and never taken as the
   answer to a later request.
4. **Given** 10 consecutive failed requests, or more than 50% failed after at least 20 requests,
   **Then** the run stops with a clear message, and everything written so far is kept (D10).
5. **Given** the simulation clock, **Then** waiting for the algorithm never changes any time in
   `output.csv` (the clock pauses, D10).

---

### User Story 4 - Command-line use (Priority: P4)

A user runs one command with the files and the algorithm address and gets the output files and a
summary, or a clear error.

**Why this priority**: this is how experiments, the demo and other teams use the simulator.

**Independent Test**: run the command against a local `algo-server`, and with invalid inputs.

**Acceptance Scenarios**:

1. **Given** `simulate --config C --requests R --algo localhost:5000`, **When** an algorithm server
   is listening, **Then** `output.csv` and `errors.log` are written in the current folder, the
   summary is printed, and the exit code is 0.
2. **Given** `--out` and `--errors`, **Then** those paths are used.
3. **Given** an invalid config or request file, **Then** the command fails with the contract
   validation message from feature 001 and exit code 2, before connecting.
4. **Given** an address where nothing listens, or a malformed `--algo`, **Then** the command fails
   with a clear message and a non-zero exit code.
5. **Given** a run stopped by the abort rule, **Then** the exit code is non-zero and the message
   says why.

---

### Edge Cases

- A request file with only the header: empty `output.csv` (header only), summary with 0 requests.
- Two requests at the same time: handled in file order (D19).
- A passenger whose retry is assigned to the same full elevator while it stands at their floor:
  they are served on a later pass, so the elevator never loops at the floor (D20).
- A failed boarding leaves the passenger's destination in that elevator's queue. The elevator
  still stops there, as every algorithm's prediction expects (D20).
- A pickup assigned while the doors are closing at that floor: the doors reopen with a full
  door cycle (D20).
- Elevators that pass floors they do not serve (E2 between 0 and 10) still report each floor
  passed.
- The algorithm closes the connection mid-run: every later request fails at once, and the abort
  rule stops the run.
- An algorithm that sends unsolicited or malformed lines: they are ignored while waiting for the
  matching reply.

## Requirements *(mandatory)*

### Functional Requirements

**Run and output (User Story 1)**

- **FR-001**: The simulator MUST read only `config.json` and `requests.csv`, validated with the
  contract rules from feature 001 (principle III).
- **FR-002**: It MUST be discrete-event: it jumps from event to event, and events at the same time
  run in the order they were scheduled (D17, D19).
- **FR-003**: It MUST write `output.csv` in the contract format (§12) with 3-decimal times (D18):
  `ASSIGN` at the request time, `PICKUP` and `DROPOFF` at the moment the doors are fully open (D6).
- **FR-004**: All randomness (boarding times) MUST come from one generator seeded with the
  config's `seed`, so the same inputs and algorithm give a byte-identical `output.csv` (D2).
- **FR-005**: It MUST print a summary: requests, retries, failures, and response time
  min/average/max in ms.

**Elevator rules (User Story 2)**

- **FR-006**: Motion MUST follow D8 (trapezoid or triangle). A stop may join a trip in progress
  only if the elevator can still brake for it.
- **FR-007**: Stop order MUST follow the shared LOOK rule with direction-aware pickups (D1), using
  the same code as the algorithm (`elevator_core.rules`).
- **FR-008**: At each stop: doors open, exits, boardings while there is room (`max_persons`), then
  doors close (D7). Boarding times are drawn when a passenger boards (`mean`, `std`, at least
  `min`) and reused when they leave (D2).
- **FR-009**: A passenger who cannot board gets a retry with ID `<original>-<attempt>` when the doors
  start closing (D4).
- **FR-010**: State reports MUST follow D9 and the timing rules of D20. The simulator MUST NOT
  import the allocation module: it meets the algorithm only through the link (D14, P2).
- **FR-011**: The gap rules in D20 (when a stop leaves the queue, a full elevator at its own floor,
  reopening, and orphan destinations) MUST be applied as written.

**Failures (User Story 3)**

- **FR-012**: A request with no matching reply within 5 s, or with an invalid reply (§13 rule 8),
  MUST be written to `errors.log` (ID, time, reason), left out of `output.csv`, and counted.
- **FR-013**: Replies MUST be matched by `request_id`. Late, unsolicited or malformed lines are
  ignored.
- **FR-014**: The run MUST stop after 10 consecutive failures, or when more than 50% of at least 20
  requests failed. Both thresholds and the 5 s timeout are constants in code (P4).
- **FR-015**: Waiting for the algorithm MUST NOT advance the simulation clock (D10).

**Command line (User Story 4)**

- **FR-016**: A `simulate` command MUST accept `--config`, `--requests`, `--algo HOST:PORT`
  (all required), `--out` (default `output.csv`) and `--errors` (default `errors.log`).
- **FR-017**: Input errors MUST stop the command before connecting, with exit code 2. Connection
  failure and an aborted run MUST give exit code 1 with a clear message.
- **FR-018**: The simulator MUST also be usable from code with any link object. An in-process link
  that wraps an allocator is provided for tests only. Normal runs always use TCP (P2).

### Key Entities

- **Event**: something that happens at a time: request arrival, floor pass, arrival at a stop,
  doors open, one passenger done, doors closed.
- **Simulated elevator**: position, phase (idle, moving, doors opening, transfer, doors closing),
  queue, passengers on board, and passengers waiting for it.
- **Trip**: one request while it is handled: IDs, floors, request time, drawn boarding time,
  status, assigned elevator, retry link.
- **Algorithm link**: sends the config and state reports, and sends a request and waits for its
  reply.
- **Output files**: `output.csv` (contract §12) and `errors.log` (failed requests).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The contract example gives `PICKUP` 5.100 and `DROPOFF` 22.217 (±0.001).
- **SC-002**: Over generated hours of every traffic pattern, 100% of requests are completed,
  retried to completion, or logged as failed.
- **SC-003**: Two runs with the same inputs and algorithm give byte-identical `output.csv`, both
  in-process and over TCP, and the in-process and TCP runs are identical to each other.
- **SC-004**: One simulated hour of `up_peak` for the example building (about 1,230 requests)
  completes in under 15 seconds with the smart algorithm over local TCP.
- **SC-005**: In tests, no `PICKUP` is before its `ASSIGN`, no `DROPOFF` before its `PICKUP`, and
  no elevator ever carries more than `max_persons`.

## Assumptions

- The request generator (003) and the algorithm server (004) exist and are used in tests.
- The full invariant checker (`check-run`, T2) and the metrics are feature 006. This feature
  checks the basic ordering and capacity rules in its own tests.
- `errors.log` is a small CSV (`request_id,time_s,reason`), defined here for feature 006 to read.
- The contract files in `contracts/` are used as-is and never modified (P1).
