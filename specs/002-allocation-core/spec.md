# Feature Specification: Allocation Core

**Feature Branch**: `002-allocation-core`

**Created**: 2026-12-08

**Status**: Draft

**Input**: User description: "Allocation core for the smart elevator system (feature 002), in the shared MicroPython-compatible package: CostFunction (per-passenger cost = total time + wait²/W, W=120, use_priority switch), ElevatorModel (the algorithm's prediction of one elevator: sync from ElevatorState, what-if copy with a request inserted by the shared LookQueue, commit, tracking each assigned passenger as waiting or on board), Timeline (predicted pickup/dropoff times per passenger and full-at-pickup flag, walking the queue with the shared MotionModel, door times and mean boarding time, exits before boarding), SmartAllocator (marginal cost A1, gradual priority A2, exclude elevators predicted full A3 with use_capacity switch, 0.01 tie tolerance and config-order ties A4) and NearestAllocator baseline (A5), all implementing the existing Allocator interface. Plus shared test vectors (JSON contract messages in → expected Responses out, hand-verified and recorded) with a runner that works on CPython and the MicroPython Unix port, added to CI. Out of scope: the TCP algorithm server, the simulator, the ESP32 firmware."

**Design sources**: [`allocation-method.md`](../../docs/design/allocation-method.md),
[`decisions.md`](../../docs/design/decisions.md) (A1–A5, D1, D4, D5, D6, D7, D8, D9, D19, T3),
[`low-level-design.md`](../../docs/design/low-level-design.md) §1.2,
[`testing-strategy.md`](../../docs/design/testing-strategy.md) §2.3.

## User Scenarios & Testing *(mandatory)*

The "users" of this feature are the components that will host an allocation algorithm (the PC
algorithm server and the ESP32 firmware in later features), the experiments that compare algorithms,
and other teams who want to check their algorithm against the same scenarios.

### User Story 1 - Baseline: nearest elevator (Priority: P1)

Given the contract messages of a session (config, elevator states, requests), the baseline algorithm
answers every request with the elevator closest to the pickup floor, among those that serve both
the pickup and the destination floor.

**Why this priority**: it is the simplest complete algorithm. It proves that an algorithm can be
plugged into the existing session end to end, and it is the reference that every experiment
compares the smart algorithm against (R2, A5).

**Independent Test**: feed a config, states and requests to the baseline through the session from
feature 001, and compare each reply with the hand-computed nearest elevator.

**Acceptance Scenarios**:

1. **Given** E1 at floor 2 and E2 at floor 9, both serving floors 0–10, **When** a request 3 → 8
   arrives, **Then** the answer is E1 (distance 1 vs 6).
2. **Given** E1 at floor 1 and E2 at floor 5, and a request 3 → 8 (equal distance 2), **When** the
   request arrives, **Then** the answer is E1, the elevator listed first in the config.
3. **Given** the contract's example config (E2 does not serve floors 1–9), E2 at floor 10 and E1 at
   floor 0, **When** a request 3 → 12 arrives, **Then** the answer is E1, because only E1 serves
   floor 3.
4. **Given** an elevator that is full and closest, **When** a request arrives, **Then** the baseline
   still chooses it (the baseline ignores capacity by design).

---

### User Story 2 - Predicting an elevator's timeline (Priority: P2)

For any elevator, the algorithm predicts when each of its assigned passengers will be picked up and
dropped off, using exactly the simulator's rules: LOOK stop order, motion model, door times, exits
before boarding, and the mean boarding time. It also predicts whether a passenger will find the
elevator full at their pickup floor.

**Why this priority**: every decision of the smart algorithm is built on these predictions (A1–A3).
If the predictions disagree with the simulator, the smart algorithm optimizes the wrong thing.

**Independent Test**: build predictions for hand-worked situations and compare the predicted times
with times computed by hand from the motion model and door times.

**Acceptance Scenarios**:

1. **Given** E1 from the example config, idle at floor 0, and request R1 (0 → 7) at time 3.10,
   **When** its timeline is predicted, **Then** pickup is 5.100 and dropoff is 22.217 (within
   0.001), matching the contract's worked example with boarding equal to the mean (1.2 s).
2. **Given** an elevator with passengers to drop off and to pick up at the same stop, **When** the
   timeline is predicted, **Then** all exits are counted before any boarding at that stop.
3. **Given** an elevator with capacity 2 carrying 2 passengers that it will not drop off before
   floor 6, and a new passenger to pick up at floor 4, **When** the timeline is predicted, **Then**
   the new passenger is marked "full at pickup" and does not add boarding time.
4. **Given** a what-if copy of an elevator with a new request inserted, **When** the copy is
   changed or predicted, **Then** the original elevator's queue, passengers and predictions are
   unchanged.

---

### User Story 3 - Smart allocation by marginal cost (Priority: P3)

For each request, the smart algorithm chooses the elevator that adds the least total cost to all
passengers: the new passenger's cost plus the delay it causes to passengers already assigned to
that elevator. Waiting is penalized more the longer someone has already waited. Elevators predicted
to be full at the pickup floor are avoided. Near-equal costs are treated as ties and broken by
config order, so the PC and the microcontroller always make the same choice.

**Why this priority**: this is the project's main algorithm (A1–A4). It depends on the timeline
predictions (User Story 2).

**Independent Test**: run the allocation-method worked examples and the capacity and tie scenarios
through the session, and compare each reply with the hand-verified answer.

**Acceptance Scenarios**:

1. **Given** the worked example in allocation-method §3 (E1 empty and far, E2 close but carrying 6
   passengers whose trips the new passenger would delay), **When** the request arrives, **Then** the
   smart algorithm chooses E1, while a "best for the new passenger only" rule would choose E2.
2. **Given** two elevators where one choice delays a passenger who has already waited a long time
   by slightly less than the other choice delays a passenger who has just started waiting, **When**
   priority is on, **Then** the algorithm protects the long-waiting passenger (allocation-method §3,
   priority example). **When** priority is off, **Then** it picks the smaller plain delay.
3. **Given** the closest elevator is predicted full at the pickup floor, **When** capacity checking
   is on, **Then** another elevator is chosen. **When** capacity checking is off, **Then** the
   elevator is not excluded.
4. **Given** all serving elevators are predicted full, **When** the request arrives, **Then** the
   cheapest one is still chosen (a request is always answered).
5. **Given** two elevators whose marginal costs differ by less than 0.01, **When** the request
   arrives, **Then** the elevator listed first in the config is chosen.
6. **Given** a chosen elevator, **When** the next request arrives, **Then** the earlier passenger is
   part of that elevator's predictions (the assignment was committed).

---

### User Story 4 - Shared scenarios on both runtimes (Priority: P4)

A set of fixed scenarios, each a list of contract messages with the expected replies, runs
automatically on the PC runtime and on the microcontroller runtime (without the board), and gives
identical replies on both. The same scenarios can later be sent to the real board and to other
teams' algorithms.

**Why this priority**: this is the guarantee that the algorithm on the ESP32 behaves exactly like the
one tested on the PC (T3, constitution principle IV). It needs the algorithms from User Stories 1–3.

**Independent Test**: run all scenarios on both runtimes and compare every reply with the expected
one. Change one expected reply on purpose and see the run fail.

**Acceptance Scenarios**:

1. **Given** the hand-verified scenarios (baseline, timeline, marginal cost, priority, capacity,
   ties), **When** they run on either runtime, **Then** every reply equals the expected reply.
2. **Given** a recorded scenario with at least 20 requests over several elevators, created once on
   the PC runtime, reviewed and frozen, **When** it runs on either runtime, **Then** every reply
   equals the recorded one.
3. **Given** a push or pull request, **When** the automated run executes, **Then** the scenarios run
   on both runtimes and a mismatch fails the run.

---

### Edge Cases

- A request whose pickup and destination are served by exactly one elevator: that elevator is
  chosen by both algorithms, whatever its cost or load.
- A request arrives before any elevator state was received: predictions start from each elevator's
  `initial_floor`, empty queue, at the request time.
- An elevator state's time is earlier than the request time: predictions start at the request time,
  from the reported floor and queue.
- An elevator state reports a queue different from the algorithm's own prediction: the reported
  queue wins (D9).
- An assigned passenger's remaining stops no longer appear in the reported queue (for example, they
  found the elevator full and will come back as a new request, D4): the passenger is dropped from
  that elevator's predictions.
- `persons` is present in an elevator state: the on-board count is corrected to it. When absent, the
  algorithm's own count is used (A3).
- A pickup at the elevator's current floor while it is idle: the doors open immediately (no travel),
  as in the contract example (D19).
- Basement floors and elevators with gaps in their served floors (E2 in the example config) are
  handled like any other floors.
- A request for which no elevator serves both floors cannot be answered correctly: this is reported
  as an error through the session and no reply is sent (the input violates contract §13 rule 6).

## Requirements *(mandatory)*

### Functional Requirements

**Baseline (User Story 1)**

- **FR-001**: The baseline MUST choose, among elevators serving both the pickup and destination
  floors, the one whose last reported floor is closest to the pickup floor, with ties going to the
  elevator listed first in the config (A5).
- **FR-002**: The baseline MUST ignore capacity and delays to other passengers.

**Predictions (User Story 2)**

- **FR-003**: The algorithm MUST keep, per elevator, its current floor, time, stop queue, and the
  passengers assigned to it, each marked waiting (not yet picked up) or on board.
- **FR-004**: On every elevator state, the algorithm MUST replace that elevator's floor, time and
  queue with the reported values (D9), correct the on-board count from `persons` when present, and
  update passenger status: when a stop is served, waiting passengers whose pickup is that stop
  become on board, and on-board passengers whose destination is that stop are removed.
- **FR-005**: The algorithm MUST be able to make a what-if copy of an elevator with a new request
  inserted into its queue by the shared LOOK rule (D1), without changing the original.
- **FR-006**: The algorithm MUST predict, for each passenger of an elevator, the pickup time and the
  dropoff time (doors fully open, D6), walking the queue in order with the shared motion model (D8),
  door open and close times, all exits before boarding at each stop (D7), and the elevator's mean
  boarding time for each exit and each boarding.
- **FR-007**: The prediction MUST mark a passenger "full at pickup" when the elevator would be at
  capacity (`max_persons`, D5) on arrival at their pickup floor, and such a passenger MUST NOT add
  boarding time.
- **FR-008**: Predictions MUST start at the later of the elevator's reported time and the current
  request time.

**Smart algorithm (User Story 3)**

- **FR-009**: The per-passenger cost MUST be `(dropoff − request time) + (pickup − request time)² / W`
  with `W = 120` by default (A2; later changed to 1200, see A2 in `docs/design/decisions.md`). With priority switched off, the cost MUST be the first term only.
- **FR-010**: For each serving elevator, the smart algorithm MUST compute the marginal cost: total
  cost of all its passengers with the new request inserted, minus their total cost without it (A1).
- **FR-011**: With capacity checking on, elevators predicted full at the new passenger's pickup
  floor MUST be excluded, unless all serving elevators are predicted full, in which case all remain
  candidates (A3). With capacity checking off, no elevator is excluded.
  (Later changed: a full elevator is priced instead of excluded, see A3 in `docs/design/decisions.md`.)
- **FR-012**: Among the remaining candidates, the lowest marginal cost MUST win. Costs within 0.01 of
  the lowest MUST be treated as equal, and among equals the elevator listed first in the config MUST
  win (A4).
- **FR-013**: After choosing, the algorithm MUST commit the request to the chosen elevator, so it is
  part of all later predictions.
- **FR-014**: The weight `W`, the tie tolerance, and the two switches (priority, capacity) MUST be
  parameters of the algorithm with the defaults above. They are never read from the simulation
  input (P4).
- **FR-015**: Both algorithms MUST implement the existing algorithm interface from feature 001 and
  work unchanged through the existing session.
- **FR-016**: Both algorithms and all prediction logic MUST run unchanged on the microcontroller
  runtime (D11).

**Shared scenarios (User Story 4)**

- **FR-017**: Each scenario MUST be stored as a file containing only contract messages (in order),
  the expected replies, the algorithm and its parameters, and a short name and description.
- **FR-018**: Hand-verified scenarios MUST cover at least: each baseline acceptance scenario, the
  contract example timeline, the marginal-cost worked example, the priority example (on and off),
  the capacity exclusion (on and off, and all-full), and a tie within 0.01.
- **FR-019**: At least one recorded scenario with 20 or more requests MUST exist, produced by the
  PC runtime, reviewed, and frozen.
- **FR-020**: No scenario MAY depend on a cost difference close to the 0.01 tie tolerance (within
  0.005 of it), so the microcontroller's lower float precision cannot legitimately change a reply.
- **FR-021**: A single runner MUST execute all scenarios on the PC runtime (as part of the test
  suite) and on the microcontroller runtime, reporting each mismatch with the scenario name and the
  request ID.
- **FR-022**: The automated run (CI) and the single local test command MUST include the scenarios
  on both runtimes.

### Key Entities

- **Elevator model**: the algorithm's picture of one elevator: floor, time, queue, and assigned
  passengers with their status (waiting or on board), built from the config and corrected by every
  elevator state.
- **Assigned passenger**: a committed request (ID, request time, pickup floor, destination floor)
  and its status. This is internal to the algorithm, not a contract message.
- **Timeline**: the predicted pickup time, dropoff time and "full at pickup" flag for every passenger
  of one elevator.
- **Cost function**: turns a passenger's request time and predicted pickup and dropoff times into a
  cost, with the priority weight `W`.
- **Smart algorithm / baseline algorithm**: the two implementations of the algorithm interface.
- **Scenario (vector)**: a named list of contract messages, the algorithm and parameters to use, and
  the expected replies.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every hand-verified scenario produces exactly the expected reply on both runtimes.
- **SC-002**: The recorded scenario (20+ requests) produces identical replies on the PC runtime and
  the microcontroller runtime.
- **SC-003**: The predicted pickup and dropoff for the contract example match 5.100 and 22.217
  within 0.001.
- **SC-004**: In the worked example, the smart algorithm and a "nearest" or "best for the new
  passenger" rule choose different elevators, and the smart choice has the lower total cost for all
  passengers.
- **SC-005**: Deciding one request with 4 elevators and 20 assigned passengers each takes under
  50 ms on the PC runtime, leaving ample margin for the slower microcontroller under the 300 ms
  average target (T5).
- **SC-006**: Changing any expected reply in a scenario file makes the automated run fail and name
  the scenario and request.

## Assumptions

- The algorithm interface, session, motion model and LOOK queue from feature 001 are used as they
  are. The shared LOOK queue is the same one the simulator will use, so predictions follow the
  simulator's stop order (constitution principle II).
- The algorithm sees only contract messages. It cannot know the simulator's random boarding draws,
  so it uses the mean boarding time. The difference does not accumulate, because a fresh elevator
  state precedes every request (D9).
- Predictions treat an elevator as stopped at its reported floor with doors closed at the start of
  the prediction. Mid-trip motion and doors already open are not modeled. This approximation is
  corrected at every request by fresh states.
- When a passenger finds the elevator full, the simulator sends a new request (D4). The algorithm
  does not rely on the ID format of that new request: the old passenger disappears from its
  predictions once their stops leave the reported queue.
- The PC algorithm server, the simulator, the ESP32 firmware and running scenarios against the real
  board are out of scope. They come in later features, which reuse these scenarios unchanged.
- The contract files in `contracts/` are used as-is and never modified (P1).
