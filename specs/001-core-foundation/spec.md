# Feature Specification: Core Foundation

**Feature Branch**: `001-core-foundation`

**Created**: 2026-12-08

**Status**: Draft

**Input**: User description: "Core foundation for the smart elevator allocation system: contract I/O (read, write and validate config.json, requests.csv, output.csv against the fixed class contract in contracts/, including all contract §13 rules, 3-decimal times), the shared MicroPython-compatible elevator rules (ElevatorSpec, MotionModel with trapezoid/triangle travel time, position and braking checks, LookQueue with LOOK stop ordering), the shared protocol module (message classification by shape, JSON-line encode/decode, LineBuffer, AlgorithmSession dispatching to an Allocator interface), plus the test infrastructure (pytest layout per testing-strategy.md) and GitHub Actions CI running on every push to every branch, every PR to main, and manually. The allocation algorithms themselves are out of scope (feature 002)."

**Design sources**: [`decisions.md`](../../docs/design/decisions.md) (P1–P4, D1, D5, D8, D9, D11,
D13, D14, D18, T1, T4), [`low-level-design.md`](../../docs/design/low-level-design.md) §1 and §4,
[`testing-strategy.md`](../../docs/design/testing-strategy.md).

## Clarifications

### Session 2026-12-08

- Q: In the LOOK queue, is a passenger traveling opposite to the elevator's current direction picked
  up on the current pass, or only on a pass in the passenger's direction? → A: Only on a pass in
  the passenger's direction (direction-aware pickup, as in real elevators). Recorded in D1.

## User Scenarios & Testing *(mandatory)*

The "users" of this feature are the other parts of the system (generator, simulator, algorithm
service, analysis, GUI), the developers building them, and other teams whose files and algorithms
must interoperate with ours through the shared class contract.

### User Story 1 - Read, write and validate contract files (Priority: P1)

A developer of any component loads a building configuration, a requests file or an output file and
gets either valid data or a clear explanation of exactly what is wrong. Components that produce
files write them in exactly the contract format, so any team can read them.

**Why this priority**: every other component starts by reading the contract files. Without
trustworthy loading and validation, nothing downstream can be built or compared fairly (P1).

**Independent Test**: load the contract's example config (accepted), then load deliberately broken
configs and requests (each rejected with a message naming the problem), and write then re-read a
requests file and an output file.

**Acceptance Scenarios**:

1. **Given** the contract's example config, **When** it is loaded, **Then** it is accepted and both
   elevators, their served floors and parameters are available.
2. **Given** a config with an unknown key anywhere, **When** it is loaded, **Then** it is rejected
   and the message names the unknown key.
3. **Given** a config where elevator `E2` has `initial_floor` 5, which is not among its served
   floors, **When** it is loaded, **Then** it is rejected with a message naming `E2` and the floor.
4. **Given** a requests file whose rows are not sorted by time, **When** it is read, **Then** it is
   rejected with a message naming the first out-of-order row.
5. **Given** a list of requests, **When** it is written and read back, **Then** the same requests
   are returned, with times equal within 0.001 and written with 3 decimals.
6. **Given** a response that assigns an elevator not serving the request's source floor, **When**
   it is validated, **Then** it is rejected with a message naming the elevator and the floor.

---

### User Story 2 - Shared elevator rules (Priority: P2)

The simulator, the algorithm and the GUI all compute elevator behavior with the same rules: how
long a trip takes, where an elevator is during a trip, whether it can still stop at a floor, and in
which order it serves its stops. Because the same rules run on the PC and on the microcontroller,
predictions always match what the simulator does.

**Why this priority**: the simulator (motion, stops) and the allocation algorithm (feature 002)
both depend on these rules. They must be exact and shared before either can be built (D1, D8).

**Independent Test**: compute travel times and positions for known distances, check braking
decisions near the limit, and insert trips into a stop queue and compare the resulting order with
hand-worked LOOK examples.

**Acceptance Scenarios**:

1. **Given** elevator `E1` from the example config, **When** the travel time for 7 floors is
   computed, **Then** it is 11.417 s (within 0.001), matching the contract's worked example.
2. **Given** elevator `E1`, **When** the travel time for 1 floor is computed, **Then** it is
   3.651 s (within 0.001), because the elevator never reaches top speed.
3. **Given** a trip from floor 0 to floor 7, **When** the position is asked at departure, halfway
   through the trip time and at arrival, **Then** it is 0, 3.5 and 7 respectively.
4. **Given** `E1` (top speed 0.8 floors/s, acceleration 0.3, so braking distance at top speed is
   about 1.067 floors) moving up at top speed and passing floor 4.0 on a trip from 0 to 10, **When**
   asked whether it can stop at floor 5, **Then** the answer is "no" (1.0 floor left), and for
   floor 6, "yes" (2.0 floors left).
5. **Given** an elevator at floor 4 going up with queue `[7, 10]`, **When** a trip from 8 to 2 is
   inserted, **Then** the queue becomes `[7, 10, 8, 2]`: the passenger travels down, so floor 8 is
   served on the way down, not on the way up.
6. **Given** an elevator at floor 4 going up with queue `[7, 10]`, **When** a trip from 5 to 9 is
   inserted, **Then** the queue becomes `[5, 7, 9, 10]`: same direction and ahead, so both stops join
   the current pass.
7. **Given** an elevator at floor 4 going up with queue `[7, 10]`, **When** a trip from 2 to 6 is
   inserted, **Then** the queue becomes `[7, 10, 2, 6]` (floor 2 is behind it, so it is served on
   the way back, and 6 after that).
8. **Given** a queue that already contains floor 7, **When** a trip whose pickup is floor 7 is
   inserted, **Then** floor 7 appears only once.

---

### User Story 3 - Exchange contract messages over a stream (Priority: P3)

The simulator and an algorithm service exchange contract messages, one per line, over a network
stream. Each side recognizes which message arrived from its fields alone, reassembles messages that
arrive in pieces, and the algorithm side routes each message to the right handler and replies only
to requests.

**Why this priority**: needed by the simulator, the PC algorithm server and the ESP32 firmware, but
it can be built and tested after the file and rule foundations (D13).

**Independent Test**: feed byte chunks containing split and combined messages into a line buffer,
classify each message, and run a session with a stand-in algorithm that records calls.

**Acceptance Scenarios**:

1. **Given** messages with a `building` key, a `src` key, a `queue` key, and only `request_id` and
   `elevator_id`, **When** classified, **Then** they are recognized as config, request, elevator
   state and response respectively.
2. **Given** one message split across three chunks, **When** the chunks are fed in order, **Then**
   exactly one complete message is produced, after the last chunk.
3. **Given** one chunk containing two complete messages and half of a third, **When** fed, **Then**
   two messages are produced, and the third is produced when its remainder arrives.
4. **Given** a session with a stand-in algorithm, **When** it receives a config, two elevator states
   and a request, **Then** the algorithm is notified of each in order, and only the request produces
   a reply, in contract response format.
5. **Given** a malformed line, **When** the session receives it, **Then** it is reported as an error,
   produces no reply, and the session keeps handling later messages.

---

### User Story 4 - Automated tests on every change (Priority: P4)

Every push to any branch, every pull request to `main`, and a manual trigger run the full automated
test suite, including running the shared modules on the microcontroller runtime. The result is
visible next to each commit. A developer can run the same tests locally with one command.

**Why this priority**: required by the constitution (T1, T4) and protects all later features, but it
delivers value only once there are tests to run.

**Independent Test**: push a commit with passing tests and see a passing result, then push a commit
with a deliberately failing test and see a failing result that names the test.

**Acceptance Scenarios**:

1. **Given** a push to any branch, **When** the automated run finishes, **Then** a pass or fail
   result is shown next to the commit.
2. **Given** a pull request to `main`, **When** it is opened or updated, **Then** the tests run on
   the merge result and the result is shown on the pull request.
3. **Given** shared code that uses a feature the microcontroller runtime does not support, **When**
   the automated run executes, **Then** it fails.
4. **Given** a local checkout, **When** the developer runs the single test command, **Then** the same
   suites run as in the automated run.

---

### Edge Cases

- A requests file with only the header line is valid and yields no requests.
- Requests with equal times are ordered by `request_id`. A file that orders them otherwise is
  rejected.
- Negative floors (basements) are handled everywhere like other floors.
- An elevator whose floors are given as an array with gaps (e.g. `[0, 10, 11, …]`) serves only those
  floors. Travel distance between two served floors is still their numeric difference.
- Travel time for distance 0 is 0. Travel time exactly at the trapezoid/triangle boundary
  (`distance = v²/a`) is the same from both formulas.
- Position asked after the trip time has elapsed is the destination floor. Asked before departure
  (negative elapsed), it is the origin floor.
- A request with `src = dst`, or whose floors no single elevator serves, is rejected (contract §13
  rule 6).
- A `boarding_time_s` with `min > mean`, a floor range with `max < min`, duplicate elevator IDs, or a
  `lobby_floor` outside the building are rejected (contract §13 rules 1, 4, 5, 7).
- A message matching none of the four shapes is classified as unknown, and the session reports it
  without replying.
- A line buffer receiving an empty chunk produces no messages and keeps its partial data.
- CSV files with Windows line endings are read correctly.

## Requirements *(mandatory)*

### Functional Requirements

**Contract files (User Story 1)**

- **FR-001**: The system MUST load a building configuration and validate it against the contract
  schema, rejecting any missing required key, wrong type, out-of-range value or unknown key.
- **FR-002**: The system MUST enforce contract §13 rules 1–5 and 7 on configurations: unique elevator
  IDs, elevator floors within building floors, `initial_floor` among the elevator's floors,
  `max ≥ min` in ranges, `min ≤ mean` for boarding time, and `lobby_floor` among building floors.
- **FR-003**: Every validation failure MUST produce a message that names the offending element (key,
  elevator ID, floor, row or request ID) and the rule broken.
- **FR-004**: The system MUST accept both forms of a floor set (range and array) and expose the
  resulting set of floors.
- **FR-005**: The system MUST read a requests file, requiring the exact contract header, rows sorted
  by time then `request_id`, and contract §13 rule 6 for every row.
- **FR-006**: The system MUST write a requests file with the exact contract header, rows sorted by
  time then `request_id`, and times with 3 decimals (D18).
- **FR-007**: The system MUST write output rows with the exact contract output header, one of the
  events `ASSIGN`, `PICKUP`, `DROPOFF`, and times with 3 decimals, and MUST read output files back.
- **FR-008**: The system MUST validate a response against its request and the configuration (contract
  §13 rule 8): the elevator exists and serves both the source and destination floors.

**Elevator rules (User Story 2)**

- **FR-009**: The system MUST build an elevator description from a contract elevator entry and
  answer whether the elevator serves a given floor.
- **FR-010**: The system MUST compute travel time for a distance using the motion model (D8):
  `d/v + v/a` when `d ≥ v²/a`, otherwise `2·√(d/a)`.
- **FR-011**: The system MUST compute an elevator's fractional floor at any elapsed time during a
  trip, consistent with the same motion model, exact at departure and arrival.
- **FR-012**: The system MUST decide whether a moving elevator can still stop at a given floor, based
  on its current speed and braking distance `v²/(2a)` (D8).
- **FR-013**: The system MUST maintain an elevator's stop queue under the LOOK rule (D1): continue in
  the current direction while stops remain in that direction, then reverse. Inserting a trip adds
  its pickup and dropoff floors in LOOK order, with each floor at most once per pass, and the
  dropoff always after its pickup. A pickup is served only on a pass in the passenger's direction
  of travel (`dst` above `src` → an upward pass, below → a downward pass), as in a real elevator
  whose direction lantern tells passengers whether to board.
- **FR-014**: The stop queue MUST provide the next stop, removal of a reached stop, the stop list in
  exactly the contract's `ElevatorState.queue` form, and the inferred direction (up, down, idle) (D9).
- **FR-015**: The elevator rules and the protocol MUST run unchanged on the microcontroller runtime,
  using only features that runtime supports (D11).

**Message exchange (User Story 3)**

- **FR-016**: The system MUST classify a message by its fields alone: `building` → config, `src` →
  request, `queue` → elevator state, only `request_id` and `elevator_id` → response, anything else
  → unknown (D13).
- **FR-017**: The system MUST encode a message as exactly one line of JSON terminated by a newline,
  and decode one line back into the same message.
- **FR-018**: The system MUST reassemble complete lines from arbitrary byte chunks: messages split
  across chunks, several messages in one chunk, and empty chunks.
- **FR-019**: The system MUST provide an algorithm interface with three notifications (config,
  elevator state, request), where only the request notification returns a chosen elevator ID.
- **FR-020**: The system MUST provide a session that routes each incoming message to the matching
  notification, returns a contract response only for requests, and reports malformed or unknown
  messages without replying and without stopping.

**Tests and automation (User Story 4)**

- **FR-021**: The test suite MUST follow the layout in the testing strategy (unit, golden, vectors,
  integration, invariants, hardware, fixtures), with this feature populating the unit tests for its
  modules and the motion part of the golden example (7-floor trip = 11.417 s).
- **FR-022**: The tests for the shared elevator rules and protocol MUST also run on the
  microcontroller runtime on the developer's machine, without the board.
- **FR-023**: Automated runs MUST start on every push to every branch, on every pull request to
  `main`, and on manual request, and MUST run both the full suite and the microcontroller-runtime
  tests (T4).
- **FR-024**: A single local command MUST run the same suites as the automated run.

### Key Entities

- **Building configuration**: the contract's `SimulationConfig` (seed and building with floors,
  optional metadata and elevators). Loaded once, validated, then read-only.
- **Floor set**: a range or array of integer floors, used for the building and each elevator.
- **Elevator description**: one elevator's static data (ID, served floors, initial floor, capacity,
  door times, top speed, acceleration, boarding-time distribution).
- **Motion model**: the trip-time, position and braking rules of one elevator.
- **Stop queue**: an elevator's ordered list of floors to stop at, with its direction.
- **Request / Response / Elevator state**: the contract messages, in exactly their contract shape.
- **Requests file / Output file**: the contract CSV files, one row per request or per event.
- **Algorithm interface and session**: the three notifications an algorithm handles, and the router
  that delivers messages to them.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The contract's example configuration is accepted, and each of the configuration and
  file rules in contract §13 (8 rules) has at least one test where breaking it is rejected with a
  message naming the offending element.
- **SC-002**: Requests and output files survive a write-then-read round trip with every value
  unchanged (times within 0.001).
- **SC-003**: Computed travel times for the contract example match the worked example: 7 floors on
  `E1` = 11.417 s and 1 floor = 3.651 s, within 0.001.
- **SC-004**: All hand-worked LOOK ordering examples in this spec produce exactly the expected queue.
- **SC-005**: The shared rules and protocol tests pass identically on the PC runtime and on the
  microcontroller runtime.
- **SC-006**: A pass or fail result appears next to every pushed commit and pull request within
  5 minutes, and a deliberately broken test turns it to fail with the test named.
- **SC-007**: A developer can run all tests locally with one command in under 1 minute.

## Assumptions

- Technologies are fixed by the constitution and earlier decisions: Python on the PC, MicroPython on
  the ESP32 (D11), `pytest` for tests (T1), GitHub Actions for automated runs (T4), and the
  MicroPython Unix port to run shared-module tests on the PC (T3).
- Schema validation may use a schema library on the PC only. The shared modules (rules, protocol)
  never depend on it.
- The allocation algorithms, timelines and cost function are out of scope (feature 002). The
  session in this feature is tested with a stand-in algorithm.
- The simulator, generator, analysis and GUI are out of scope. The full golden test (`PICKUP` 5.100,
  `DROPOFF` 22.217) needs the simulator and is completed in that feature. This feature covers its
  motion part.
- The shared contract files in `contracts/` are used as-is and never modified (P1).
- Contract dicts are passed between modules in their contract shape. Internal classes may hold
  derived data (e.g. a floor set) but never change what is read or written.
