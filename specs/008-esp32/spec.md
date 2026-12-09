# Feature Specification: ESP32 Algorithm over WiFi

**Feature Branch**: `008-esp32`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: "ESP32 firmware (feature 008, assignment item 11): the smart allocation
algorithm runs on an ESP32 and talks to the simulator over WiFi, exactly like the PC algorithm
server (P3, D11-D14). The board opens its own access point `Elevator-ESP32` at 192.168.4.1:5000,
the LED blinks when ready and stays on while the simulator is connected. Plus the hardware
checklist automation (T5): `tests/hardware/run_checks.py`, an upload script, and README demo
steps. The lecturer left the platform open, so MicroPython (D11) is our choice."

**Design sources**: [`decisions.md`](../../docs/design/decisions.md) (P3, D10, D11, D12, D13, D14,
T5, and the new D23), [`low-level-design.md`](../../docs/design/low-level-design.md) §5,
[`architecture.md`](../../docs/design/architecture.md),
[`testing-strategy.md`](../../docs/design/testing-strategy.md) §2.6,
[`hardware-checklist.md`](../../docs/testing/hardware-checklist.md), constitution principles III, IV.

## User Scenarios & Testing *(mandatory)*

The users are the person giving the demo, the person preparing the board, and the graders who
check that the ESP32 really runs the same algorithm as the PC.

### User Story 1 - Run the simulation against the ESP32 (Priority: P1)

The presenter powers the board, connects the PC to its WiFi network and runs the simulator with
the board's address. The run finishes, and its `output.csv` is identical to a run against the PC
algorithm server with the same inputs.

**Why this priority**: assignment item 11. Without it there is no hardware part.

**Independent Test**: the firmware's server loop runs on the PC (MicroPython Unix port), the
simulator runs against it, and the result is byte-identical to a run against `algo-server`.

**Acceptance Scenarios**:

1. **Given** the board is powered, **When** it finishes starting, **Then** the WiFi network
   `Elevator-ESP32` (password `elevator123`) is up, the server listens on `192.168.4.1:5000`, and
   the LED blinks.
2. **Given** the PC is on that network, **When** the simulator runs with
   `--algo 192.168.4.1:5000`, **Then** the LED stays on during the run, every request is answered,
   and `output.csv` equals the PC run's file.
3. **Given** a run has ended (the simulator closed the connection), **When** a new run starts,
   **Then** it is served with a fresh algorithm state, and the LED goes back to blinking between runs.
4. **Given** a bad line arrives (not JSON, unknown message), **When** the board reads it, **Then**
   it skips the line, prints the problem over USB, and keeps serving (same rules as the PC server).

---

### User Story 2 - Check the board automatically (Priority: P2)

Before a demo, one command checks the board: all shared vectors answered correctly over WiFi, a
full run identical to the PC, response times within limits, and a long run without failures. It
prints ✓ or ✗ per check and saves a report.

**Why this priority**: T5. It proves item 11 with numbers and catches a bad upload before the demo.

**Independent Test**: point the check command at the firmware running on the PC and see every
automated check pass; point it at a closed port and see a clear failure.

**Acceptance Scenarios**:

1. **Given** the board is reachable, **When** the checks run, **Then** checks 3 (vectors), 4 (full
   run identical), 5 (average response < 300 ms, maximum < 2 s) and 8 (long run, no failures) are
   reported with ✓ or ✗ and the measured numbers.
2. **Given** the board is not reachable, **When** the checks run, **Then** the command says so in
   one line and exits with a non-zero code, without a traceback.
3. **Given** any run of the checks, **When** it ends, **Then** a dated report is saved, ready to
   copy into the Results Log of the hardware checklist.

---

### User Story 3 - Prepare the board (Priority: P3)

The person preparing the board flashes MicroPython once, then uploads the shared core and the
firmware with one command, and watches the board's log over USB.

**Why this priority**: needed once per board and after each code change, not during the demo.

**Independent Test**: the upload command lists exactly the files it will copy (a dry run) and the
list contains the shared core and the firmware, without tests or caches.

**Acceptance Scenarios**:

1. **Given** a board with MicroPython, **When** the upload command runs, **Then** it copies the
   shared core and the firmware files and resets the board.
2. **Given** no board is connected, **When** the upload command runs, **Then** it stops with a
   clear message.
3. **Given** the board is running, **When** its USB log is viewed, **Then** it shows the start-up
   line, each connection with its request count, and the free memory every 100 requests.

---

### Edge Cases

- The simulator disconnects mid-run (closed or crashed): the board ends that connection cleanly
  and waits for the next one.
- The board is unplugged mid-run: the simulator's existing failure rules apply (D10: errors log,
  stop after 10 failures in a row). Nothing new on the PC side.
- A second simulator connects while one is being served: it waits until the first ends (one
  connection at a time, like the PC server).
- A very long message (a state with a long queue) arrives in several WiFi packets: lines are
  joined before decoding (shared line buffer).
- Memory: a long run must not run the board out of memory; free memory is reclaimed regularly and
  reported.
- Number precision: the board's floats are less precise than the PC's. Costs within 0.01 count
  as equal (D13 tie rule), so answers stay identical.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: On power-up the board MUST start its own WiFi access point `Elevator-ESP32` with
  password `elevator123` at address `192.168.4.1`, and listen on port 5000 (D12).
- **FR-002**: The board MUST speak the same protocol as the PC algorithm server: contract JSON
  messages, one per line, answering each request with one response (D13), using the shared core
  without changes (D11, D14).
- **FR-003**: The board MUST run the smart algorithm by default. The algorithm choice MUST be a
  single setting in one file.
- **FR-004**: The board MUST serve one connection at a time, with a new algorithm state for each
  connection, and return to waiting when a connection ends or fails.
- **FR-005**: Bad lines MUST be skipped and reported over USB without stopping the server.
- **FR-006**: The LED MUST blink while waiting for a connection and stay on while one is served.
- **FR-007**: The board MUST print to USB: a start-up line with the address and algorithm, each
  connection's start and end with the counts of requests and answers, and the free memory every
  100 requests. It MUST reclaim memory regularly during a run.
- **FR-008**: The firmware's server loop MUST also run on the PC (MicroPython Unix port and
  CPython) with the board-only parts (WiFi, LED) left out, so the full behaviour is tested without
  a board.
- **FR-009**: A check command MUST run the automated hardware checks 3, 4, 5 and 8 against a given
  address, print ✓ or ✗ per check with measured values, save a dated report, and exit non-zero if
  any check fails or the address is unreachable.
- **FR-010**: Check 4 MUST compare the board's full run with a run against the same algorithm on
  the PC, with the same config and requests, and pass only if the two `output.csv` files are
  identical.
- **FR-011**: An upload command MUST copy only the shared core and the firmware to the board and
  reset it. It MUST offer a dry run that lists the files.
- **FR-012**: The README MUST give the demo steps and the one-time board setup. The hardware
  checklist MUST point to the real commands.

### Key Entities

- **Firmware**: the code on the board: start-up (access point, LED), the server loop, settings.
- **Server loop**: accepts a connection, feeds its bytes to the shared stream session, sends the
  replies, and reports counts. Platform-neutral.
- **Board layer**: the WiFi access point and the LED. Board-only.
- **Check report**: date, address, firmware commit, result and numbers per automated check.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A full simulation run against the firmware's server loop on the PC produces an
  `output.csv` identical to the PC algorithm server's, on every test run.
- **SC-002**: The check command passes every automated check against the firmware running on the
  PC, and fails with a one-line message against an unreachable address.
- **SC-003**: On the real board (manual, hardware checklist): average response < 300 ms, maximum
  < 2 s, and a one-hour simulated run without failures.
- **SC-004**: The presenter can go from power-up to a running simulation in under 2 minutes by
  following the README.

## Assumptions

- The lecturer did not specify the board's language, so MicroPython (D11) is used. D11's open
  point is closed as "our choice".
- The board is an ESP32 DevKit with the on-board LED on GPIO 2 (one setting if it differs).
- The board's software is flashed once with the official MicroPython firmware; flashing is
  documented, not automated.
- Tests in CI run without a board. The real-board results are entered manually in the hardware
  checklist's Results Log.
- No change to the contract, the simulator or the shared core is needed.
