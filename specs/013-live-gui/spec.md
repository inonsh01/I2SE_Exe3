# Feature Specification: Live view of a run against the ESP32

**Feature Branch**: `013-live-gui`
**Created**: 2026-12-21
**Status**: Draft
**Input**: "I want our own GUI for what happens live on the ESP." The user chose: a live building
view plus an ESP panel.

## User Scenarios & Testing

### User Story 1 - Watch the building while the board decides (Priority: P1)

A student connects the PC to `Elevator-ESP32` and starts the live view. A window shows the same
building as the replay: elevators moving, doors opening, people waiting and riding. Everything
happens as the simulation runs, at a pace a person can follow. Each elevator is chosen by the
board at that moment.

**Why this priority**: it is the request. It shows the board working, not a recording.

**Independent Test**: start the live view against a PC algorithm server or the board. The cars
move as requests are assigned, and when the run ends its `output.csv` passes `check-run`.

**Acceptance Scenarios**:

1. **Given** the board (or any algorithm server) at `HOST:PORT`, **When** the live view starts,
   **Then** the window opens at simulated time 0, the clock runs at the chosen speed (default
   x10), and the cars move as the simulation runs.
2. **Given** a running live view, **When** the run ends, **Then** the window stays open on the
   last moment and the run's `output.csv` and `errors.log` are written, identical to a `simulate`
   run with the same inputs.
3. **Given** a running live view, **When** the user presses space, **Then** the simulation and
   the clock pause, and space again resumes them. Up and down change the speed.

### User Story 2 - See every decision of the board (Priority: P1)

Next to the building a panel lists the latest requests as they are decided: request id,
`src → dst`, the elevator the board chose, and how long the board took. It also shows the address,
the connection state, the counts of decisions and failures, and the average and maximum response
time with a small chart of recent response times.

**Why this priority**: it is what makes it a view "of the ESP".

**Independent Test**: run against an algorithm server; the panel's list matches the run's
`ASSIGN` rows and its counts match the simulator's summary.

**Acceptance Scenarios**:

1. **Given** a decision, **When** the board answers, **Then** the panel shows it at the top of
   the list with its time in milliseconds.
2. **Given** the board does not answer (timeout or disconnect), **When** the request fails,
   **Then** the panel shows it in red with the reason, and the failure count goes up. After the
   simulator's abort rule (D10) the panel says the run was stopped and why.
3. **Given** the simulation is waiting for the board, **Then** the panel shows "waiting for the
   board" and the clock holds still, as in the simulator (the clock pauses while waiting).

### Edge Cases

- **No board at the address:** the command exits with the same error as `simulate`, before
  opening a window.
- **The window is closed mid-run:** the simulation stops, and the files written so far are kept.
- **Requests in the past:** the clock never runs ahead of the simulation by more than one frame.
- **Seeking:** not offered (a live run cannot jump ahead). To look back, use `replay` on the
  written files.

## Requirements

### Functional Requirements

- **FR-001**: A `live` command takes `--config`, `--requests`, `--algo HOST:PORT`, `--speed`
  (default 10, the replay's speeds), `--out` and `--errors` (same defaults as `simulate`).
- **FR-002**: The simulation is the normal simulator, paced so that simulated time follows the
  wall clock times the speed. Pacing must not change any result: `output.csv` and `errors.log`
  are byte-identical to a `simulate` run with the same inputs and algorithm.
- **FR-003**: The building is drawn by the replay's drawing code, from the simulation's live
  state, not from a finished file.
- **FR-004**: The panel shows, for each decision: request id, src, dst, chosen elevator (or the
  failure reason) and the response time; plus address, state (connecting, waiting for the board,
  running, paused, finished, stopped), decision and failure counts, average and maximum response
  time, and the last response times as a chart.
- **FR-005**: Space pauses and resumes; up and down change the speed; Esc or Q closes the window
  and stops the run.
- **FR-006**: Nothing changes for the contract, the protocol, the firmware, `simulate` or `replay`.

### Key Entities

- **Live clock:** simulated time = wall time × speed, held while paused or while waiting for the
  board.
- **Live feed:** what the simulation reports as it runs: elevator snapshots, output rows and
  decisions.
- **Decision:** request id, src, dst, elevator or failure reason, response time.

## Success Criteria

- **SC-001**: A live run against the board shows every decision within one frame of the board's
  answer.
- **SC-002**: The live run's `output.csv` is identical to `simulate` with the same inputs (tested
  with an in-process algorithm, and on the board).
- **SC-003**: At x10 a 10-minute run takes about one minute and stays smooth (60 frames a second
  on the development machine).

## Assumptions

- The PC is on the board's WiFi during the run, so it has no internet; the view is local.
- The live view is for watching and demos; experiments and checks keep using `simulate`.
