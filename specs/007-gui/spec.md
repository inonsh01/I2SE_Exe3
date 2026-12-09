# Feature Specification: GUI Replay

**Feature Branch**: `007-gui`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: "GUI replay (feature 007), PC only: replays a finished run from
config.json + output.csv like a video (D15): elevators moving between stops reconstructed exactly
from the motion model (D8), waiting passengers per floor, passengers on board, a metrics panel;
play / pause / speed / seek; two runs side by side (smart vs baseline). Event source interface so a
live view can be added later. CLI `replay --config --output [--compare]`. pygame (D16)."

**Design sources**: [`decisions.md`](../../docs/design/decisions.md) (D8, D15, D16, D21, and the
new D22), [`low-level-design.md`](../../docs/design/low-level-design.md) §7,
[`architecture.md`](../../docs/design/architecture.md) §6,
[`testing-strategy.md`](../../docs/design/testing-strategy.md) §1, constitution principles I, II, V.

## User Scenarios & Testing *(mandatory)*

The users are the person presenting the project (demo, explainer video, README media), the person
studying an algorithm's behaviour, and other teams who want to watch their own `output.csv`.

### User Story 1 - Watch a run (Priority: P1)

A user opens a finished run and watches the elevators move, stop and carry passengers, with the
waiting passengers at each floor and a panel with the time and live metrics.

**Why this priority**: assignment item 8 (simulation + GUI). It is the visible part of the project.

**Independent Test**: the reconstructed positions of the contract example run match the motion
model at chosen times; one frame is rendered without a screen and is not blank.

**Acceptance Scenarios**:

1. **Given** the contract example run (R1 0 → 7 on E1), **When** it is replayed, **Then** E1 is at
   floor 0 until 8.8 s, moves by the motion model and reaches floor 7 at 20.217 s, with the doors
   fully open at 22.217 s (D6, D15).
2. **Given** any time `t`, **When** the view is drawn, **Then** each car is at its reconstructed
   position, shows its passenger count, and each floor shows how many passengers are waiting.
3. **Given** a run with retries, **When** it is replayed, **Then** a passenger who could not board
   keeps waiting at their floor until the retry picks them up (D22).
4. **Given** a run, **When** the panel is drawn, **Then** it shows the time, the speed, passengers
   delivered so far out of the total, passengers waiting now, and the average waiting time so far.

---

### User Story 2 - Control playback (Priority: P2)

The user plays, pauses, changes speed, jumps forward and back, and seeks by clicking the progress
bar.

**Why this priority**: an hour-long run is only watchable with speed and seek.

**Independent Test**: drive the playback controller with simulated frame times and keys.

**Acceptance Scenarios**:

1. **Given** playback at speed 10, **When** 0.5 s of real time passes, **Then** the replay time
   advances 5 s.
2. **Given** a paused replay, **When** time passes, **Then** the replay time does not change.
3. **Given** any time, **When** the user seeks before 0 or past the end, **Then** the time is clamped
   to the run, and playback pauses at the end.
4. **Given** the keys (space, arrows, Home or R) and a click on the progress bar, **When** they are
   pressed, **Then** play / pause, ±10 s (±60 s with Shift), speed up / down, restart, and seek to
   the clicked time happen.

---

### User Story 3 - Compare two runs side by side (Priority: P3)

The user replays two runs of the same requests (for example smart and nearest) side by side, on
one clock.

**Why this priority**: it shows what the smart algorithm adds, for the demo and the conclusions.

**Independent Test**: render a comparison frame without a screen; both buildings are drawn, and
the clock is shared.

**Acceptance Scenarios**:

1. **Given** two runs, **When** they are replayed together, **Then** both buildings are drawn at the
   same time `t`, each with its own panel and name.
2. **Given** runs of different lengths, **When** they are replayed, **Then** the duration is the
   longer one, and the shorter run stays at its final state.

---

### User Story 4 - Command line and still images (Priority: P4)

The user starts the replay from the command line, or saves a still frame at a chosen time as a PNG
(for the README and the report) without opening a window.

**Why this priority**: it is how the replay is used, and still frames serve the README media.

**Independent Test**: run the command with `--screenshot`; check the PNG and the exit codes.

**Acceptance Scenarios**:

1. **Given** valid files, **When** `replay --config C --output O` is run, **Then** a window opens and
   the run plays.
2. **Given** `--screenshot PATH --at T`, **When** it is run, **Then** a PNG of the frame at time `T`
   is written, no window is needed, and the exit code is 0.
3. **Given** invalid files, **When** it starts, **Then** it exits with code 2 and a clear message.

---

### Edge Cases

- An empty run (header only): elevators stand at their initial floors; the panel shows 0 of 0.
- An elevator that never moves: it is drawn at its initial floor for the whole run.
- Stops without rows (orphan destinations): the car goes straight to the next visible stop (D22).
- A file that is not physically possible: the trip is drawn from the previous departure, never
  backwards in time (D22).
- Many floors (for example 25 or more): floor height shrinks to fit the window.
- Basement floors: drawn below the lobby, with negative labels.

## Requirements *(mandatory)*

### Functional Requirements

**Timeline (User Story 1)**

- **FR-001**: The replay MUST read events through an event source interface. The file source reads
  `config.json` + `output.csv`. A live source is future work (D15).
- **FR-002**: Each elevator's position at any time MUST be rebuilt from its stops and the motion
  model: arrival = doors-open time − `door_open_s`, departure = next arrival − trip time (D15, D22).
- **FR-003**: Before its first stop an elevator MUST be at its `initial_floor`.
- **FR-004**: The timeline MUST answer, for any time: each elevator's position, its door state
  (moving, doors opening / open / closing, idle) and its passengers on board, and the passengers
  waiting at each floor.
- **FR-005**: Waiting MUST count from the first `ASSIGN` to the last `PICKUP`, retries included
  (D22).
- **FR-006**: The panel MUST show time, speed, delivered / total, waiting now and average waiting
  so far.

**Playback (User Story 2)**

- **FR-007**: Playback MUST support play / pause, speeds 0.5×–100×, ±10 s and ±60 s jumps, restart
  and seek, with the time clamped to [0, duration] and auto-pause at the end.

**Comparison (User Story 3)**

- **FR-008**: Two runs MUST be drawable side by side on one shared clock.

**Command line (User Story 4)**

- **FR-009**: The command MUST be `replay --config <path> --output <path> [--compare <output2>]
  [--speed X] [--screenshot <png> [--at T]]`. Exit 0 on success, 2 on invalid input.
- **FR-010**: `--screenshot` MUST render one frame without a window and write it as a PNG.

### Key Entities

- **Event source**: gives the run's rows (file now, live later).
- **Stop**: elevator, floor, arrival, doors-open time, departure.
- **Timeline**: per elevator, its stops and trips; per passenger, waiting and riding intervals.
- **Playback state**: time, playing or paused, speed, duration.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Reconstructed positions match the motion model to 0.001 floors at tested times.
- **SC-002**: The replay draws at least 30 frames per second for one hour of `up_peak` (about 1,230
  passengers) on a laptop. Each timeline query takes under 1 ms.
- **SC-003**: A still frame of any run can be produced without a screen, so it is tested in CI.
- **SC-004**: The timeline and playback logic are covered by unit tests. The drawing is checked by
  the frame test and visually (testing strategy §1).

## Assumptions

- pygame-ce provides `import pygame` (D16). It becomes a dependency of the PC package.
- The run files follow the contract. Retries follow D4 for linking.
- Out of scope: the live view during a running simulation (future, D15), sound, editing runs.
