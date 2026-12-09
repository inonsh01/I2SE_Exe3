# Feature Specification: What-If Experiments Beyond the Contract

**Feature Branch**: `011-what-if`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User request after the conclusions: "Can the algorithm be better?" Three ideas, to be
measured:
1. When two elevators can both take a request, prefer the more restricted one, so the flexible one
   stays free for requests only it can serve. This fits the contract: an option of the smart
   algorithm, off by default.
2. Change an assignment until the passenger boards (reassignment).
3. Move an empty elevator (for example to the lobby).

Ideas 2 and 3 need things the contract does not have: a request is answered once, and no message
moves an empty car. The contract cannot change, so they are a what-if experiment only, never
part of the contract path, the algorithm server or the ESP32 (decided with the user).

**Design sources**: [`conclusions.md`](../../docs/conclusions.md) §3, §4, §7,
[`allocation-method.md`](../../docs/design/allocation-method.md) §7 (limitations),
[`decisions.md`](../../docs/design/decisions.md) (D1, D4, D20, D21, A1–A4, and the new D24),
constitution principles I, III, IV.

## User Scenarios & Testing *(mandatory)*

The users are the project team writing the conclusions, and the graders reading them.

### User Story 1 - Prefer the restricted elevator (Priority: P1)

The person running experiments turns on the smart algorithm's "prefer restricted" option with a
margin in seconds. When the more restricted elevator (fewer served floors) costs at most that much
more than the cheapest, it is chosen.

**Why this priority**: the user's own idea, and it fits the contract, so it can also run on the
algorithm server and the ESP32.

**Independent Test**: unit tests on the allocator, and the shared vectors unchanged with the
option off.

**Acceptance Scenarios**:

1. **Given** the option is off (the default), **When** any request is decided, **Then** the
   answer is exactly as before (every shared vector passes on CPython and MicroPython).
2. **Given** a margin of 30 s, the restricted elevator 10 s more expensive and not predicted full,
   **When** the request is decided, **Then** the restricted elevator is chosen.
3. **Given** a margin of 30 s and the restricted elevator 40 s more expensive, **Then** the
   cheapest is chosen.
4. **Given** the restricted elevator is predicted full and capacity checking is on, **Then** it is
   not chosen.

---

### User Story 2 - What-if: move empty elevators (Priority: P2)

In a what-if run, an elevator that becomes empty with nothing to do goes to the lobby, unless
another elevator is already there or on its way. A request that arrives while it travels is served
as usual.

**Why this priority**: it answers the "E2 is resting" observation and the morning-peak backlog
(conclusions §4, §7).

**Independent Test**: a what-if simulation where an elevator ends at floor 15 is seen to drive to
the lobby. The run passes the run checker, and nobody is lost.

**Acceptance Scenarios**:

1. **Given** E1 drops its last passenger at floor 15 and E2 is not at the lobby, **When** its doors
   close, **Then** E1 travels to the lobby by the motion model and waits there with doors closed.
2. **Given** E2 already waits at the lobby, **When** E1 becomes empty elsewhere, **Then** E1 stays
   where it is.
3. **Given** E1 is on its way to the lobby, **When** a request is assigned to it, **Then** it
   serves the request as from a normal moving state, with no lost or extra stops.
4. **Given** the elevator does not serve the lobby, **Then** it never parks.

---

### User Story 3 - What-if: reassign before pickup (Priority: P3)

In a what-if run with the smart algorithm, at every new request the algorithm reconsiders the
passengers who wait longest and are not yet being picked up. If another elevator would serve one
of them more cheaply, by more than a margin, the passenger is moved. The final `output.csv` names
the elevator that served each passenger.

**Why this priority**: it targets the "irrevocable" limitation (allocation method §7).

**Independent Test**: a crafted case where a passenger becomes clearly better served by the other
elevator is moved. Random runs with reassignment pass the run checker with nobody lost.

**Acceptance Scenarios**:

1. **Given** a waiting passenger whose elevator gets a long queue after the assignment, while the
   other elevator becomes free, **When** the next request arrives, **Then** the passenger is moved
   to the free elevator, and both elevators' stops are updated.
2. **Given** an elevator is already stopping at the passenger's floor (its next stop), **Then** the
   passenger is not moved.
3. **Given** a move, **Then** stops that no other passenger needs are removed from the old
   elevator, and the stops other passengers need are kept.
4. **Given** a what-if run, **Then** each passenger has one `ASSIGN` row, naming the elevator that
   picked them up, and the run checker passes rules 1–7 and 9.

---

### User Story 4 - Measure and conclude (Priority: P4)

The experiments script measures all three ideas over 10 seeds, and the conclusions get a new
section that answers "can it be better?" with the numbers.

**Acceptance Scenarios**:

1. **Given** the script runs, **Then** its report has a section for each idea, with smart as it is
   today as the reference.
2. **Given** the results, **Then** the conclusions say for each idea when it helps and when it
   does not, and what a contract extension would need.

### Edge Cases

- A move leaves the old elevator with no stops while it is moving: it finishes the current trip
  and waits there.
- The same passenger moved back and forth: prevented by the margin (a move must save more than it).
- A passenger blocked by a full car is retrying (a new attempt). The new attempt is a normal
  waiting passenger.
- Both what-if options at once.
- Options off: the what-if simulation gives exactly the normal simulator's output.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The smart algorithm MUST accept a "prefer restricted" margin in seconds. The default
  is 0, which means off, with behaviour identical to today. It MUST stay MicroPython-compatible.
- **FR-002**: With a margin > 0, among the elevators not excluded by the capacity rule, it MUST
  choose the one serving the fewest floors whose marginal cost is within the margin of the
  cheapest. Ties MUST go by config order.
- **FR-003**: The what-if mode MUST be a separate PC package, used by the experiments. The
  contract, the protocol, the simulator's normal path, the algorithm server and the firmware MUST
  NOT change behaviour.
- **FR-004**: Parking: an elevator that becomes empty with no stops MUST travel to the lobby if it
  serves it, is not there, and no other elevator is at or heading to the lobby. It MUST be able to
  take requests on the way.
- **FR-005**: Reassignment: at each new request, after it is assigned, the algorithm MUST
  reconsider up to N waiting passengers (the longest-waiting first, N = 10). It moves a passenger
  only if the saving is larger than a margin (5 s). It MUST NOT move a passenger whose pickup is
  the elevator's next stop.
- **FR-006**: A move MUST remove the passenger's stops from the old elevator where no other
  passenger needs them, and insert them into the new elevator by the normal LOOK rules (D1). The
  simulator and the algorithm MUST apply the same change.
- **FR-007**: What-if output MUST be a valid contract `output.csv`: one `ASSIGN` row per attempt,
  naming the final elevator, at the original assignment time. The run result MUST count the moves
  and the parking trips.
- **FR-008**: The experiments script MUST report the three ideas against smart (10 seeds) for
  up_peak and down_peak at the default rate and at 9 per minute, lunch and interfloor.
- **FR-009**: The conclusions MUST get a section with the results and their meaning.

### Key Entities

- **Prefer-restricted margin**: seconds; 0 = off.
- **What-if options**: park (on/off), reassign (on/off), reconsider limit, move margin.
- **What-if result**: the normal run result plus moves and parking trips.

## Success Criteria *(mandatory)*

- **SC-001**: With every option off, the outputs are byte-identical to today: the shared vectors,
  and a what-if run against a normal run.
- **SC-002**: Every what-if run in the experiments delivers everyone and passes the run checker.
- **SC-003**: The conclusions state, per idea, the measured change in average total time for each
  load, with the seed-to-seed spread.

## Assumptions

- Parking always goes to the lobby (`lobby_floor`, else 0, else the lowest floor), the floor that
  matters in the morning peak. Smarter parking (by time of day) is out of scope.
- Reassignment is tried for the smart algorithm only. Parking applies to any algorithm, but it is
  measured with smart.
- The what-if mode runs the algorithm in-process. It is a measurement of what a contract
  extension would be worth, not a proposal to change the shared contract.
