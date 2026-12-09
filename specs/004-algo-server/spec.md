# Feature Specification: Algorithm Server

**Feature Branch**: `004-algo-server`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: "PC algorithm server (feature 004): a TCP server that wraps the shared allocation core, so the simulator (and any other team's simulator) can ask for elevator assignments over the network. One JSON contract message per line, replies only to requests, one simulator connection at a time with a fresh allocator per connection, errors never end the session. CLI algo-server --port --algo smart|nearest --no-priority --no-capacity. The per-connection byte handling is shared with the future ESP32 firmware."

**Design sources**: [`decisions.md`](../../docs/design/decisions.md) (D10, D12, D13, D14, A1–A5, P2),
[`architecture.md`](../../docs/design/architecture.md) §3–§4,
[`low-level-design.md`](../../docs/design/low-level-design.md) §5,
[`testing-strategy.md`](../../docs/design/testing-strategy.md) §2.3–§2.4, constitution principles II and IV.

## User Scenarios & Testing *(mandatory)*

The users are the simulator (ours from feature 005, or another team's), the person running
experiments (who starts the server with the algorithm they want to measure), and the ESP32
firmware (feature 008), which reuses the same connection handling.

### User Story 1 - Answer assignment requests over the network (Priority: P1)

A simulator connects to the server, sends the building configuration, elevator state reports and
requests as contract JSON lines, and gets back one assignment line per request.

**Why this priority**: assignment items 5 and 11. The simulator only ever meets the algorithm over
the network (P2, D13), so nothing can be simulated without this.

**Independent Test**: start the server on a free local port, send the messages of a shared vector
over a real connection, and compare the replies with the vector's expected answers.

**Acceptance Scenarios**:

1. **Given** a running server with the smart algorithm, **When** a client sends a config, state
   reports and a request (one JSON object per line), **Then** it receives exactly one line,
   `{"request_id": …, "elevator_id": …}`, for that request.
2. **Given** a config or state report, **When** it is sent, **Then** the server sends nothing back.
3. **Given** every shared vector in `tests/vectors/`, **When** its messages are sent over a real
   connection to a server running that vector's algorithm and parameters, **Then** the replies equal
   the vector's expected responses.
4. **Given** a message split across several network packets, or several messages in one packet,
   **When** they arrive, **Then** each message is handled exactly once and in order.

---

### User Story 2 - Robust sessions (Priority: P2)

Bad input or an internal failure on one message never ends the session or the server. Each new
simulator connection starts from a clean algorithm.

**Why this priority**: one failing request must not stop a run (P2, D10). Experiments run the
simulator many times against the same server.

**Independent Test**: send malformed and unexpected lines between valid ones; disconnect and
reconnect; check replies and the server's log.

**Acceptance Scenarios**:

1. **Given** a malformed line, a line that is not a JSON object, or a message of unknown shape,
   **When** it is received, **Then** the server logs it, sends nothing for it, and keeps answering
   later requests on the same connection.
2. **Given** a request that no elevator can serve (or one sent before any config), **When** it is
   received, **Then** the server logs the problem and sends no reply (the simulator's timeout
   handles it, D10), and keeps answering later requests.
3. **Given** a client that disconnects (cleanly or in the middle of a line), **When** a new client
   connects, **Then** the new session starts with a fresh algorithm that remembers nothing from the
   previous one.
4. **Given** a client is connected, **When** a second client connects, **Then** the second waits
   and is served after the first disconnects.

---

### User Story 3 - Choosing the algorithm (Priority: P3)

The person running experiments starts the server with the smart algorithm, the nearest-elevator
baseline, or the smart algorithm with priority or capacity switched off.

**Why this priority**: the conclusions compare these variants (A5). The simulator does not know or
care which one is running (P2).

**Independent Test**: start servers with each option and send the same scenario; the replies match
the corresponding vectors.

**Acceptance Scenarios**:

1. **Given** no algorithm option, **When** the server starts, **Then** it uses the smart algorithm
   with priority and capacity on.
2. **Given** `--algo nearest`, **Then** the baseline is used.
3. **Given** `--no-priority` or `--no-capacity`, **Then** the smart algorithm runs with that part
   switched off.
4. **Given** `--algo nearest` together with `--no-priority` or `--no-capacity`, **Then** the server
   refuses to start with a message saying those switches apply only to the smart algorithm.

---

### User Story 4 - Command-line use (Priority: P4)

A user starts the server with one command, sees where it is listening, and stops it with Ctrl+C.

**Why this priority**: this is how the server is used in experiments and demos. It is a thin layer
over User Stories 1–3.

**Independent Test**: start the command, connect, stop it, and check messages and exit codes.

**Acceptance Scenarios**:

1. **Given** `algo-server`, **When** it starts, **Then** it listens on port 5000 on all interfaces
   and prints one line with the address and the algorithm.
2. **Given** `--port 0`, **Then** the system picks a free port and the printed line shows it.
3. **Given** a port that is already in use, **Then** the command fails at once with a clear message
   and a non-zero exit code.
4. **Given** a running server, **When** the user presses Ctrl+C, **Then** it stops cleanly with exit
   code 0.
5. **Given** a connection opens or closes, **Then** the server prints one line saying so, with the
   client address and how many requests were answered.

---

### Edge Cases

- A line with a trailing carriage return (`\r\n`) is accepted.
- Empty lines are ignored.
- A client that sends a `Response`-shaped message: logged as unexpected, no reply.
- A client that connects and closes without sending anything: logged, the server keeps listening.
- A very long state report (long queue) split across many packets is reassembled correctly.
- A new config in the middle of a session replaces the old one (the allocator decides how).
- Data left after the last newline when the client disconnects is discarded and logged.

## Requirements *(mandatory)*

### Functional Requirements

**Protocol (User Story 1)**

- **FR-001**: The server MUST accept TCP connections and exchange contract messages as UTF-8 JSON,
  one object per line (D13).
- **FR-002**: The server MUST reply to each `Request` with exactly one `Response` line, and MUST
  NOT reply to any other message.
- **FR-003**: Messages MUST be recognized by shape only, as in D13, with no envelope or extra
  fields (P1).
- **FR-004**: The server MUST handle messages split across packets and several messages in one
  packet, in order.
- **FR-005**: The reply for a request MUST be sent as soon as it is computed, without waiting for
  more input from the client.

**Sessions (User Story 2)**

- **FR-006**: Every problem with one message (malformed line, unknown shape, unanswerable request,
  algorithm exception) MUST be logged and MUST NOT end the connection or the server (D10).
- **FR-007**: Each connection MUST get a new algorithm instance.
- **FR-008**: The server MUST serve one connection at a time. Further connections wait until the
  current one closes.
- **FR-009**: The per-connection handling (bytes in → reply bytes out) MUST live in the shared core
  and follow the MicroPython subset, so the ESP32 firmware reuses it unchanged (D14, principle IV).

**Algorithm choice (User Story 3)**

- **FR-010**: The server MUST offer `smart` (default) and `nearest`, and the switches
  `--no-priority` and `--no-capacity` for `smart` (A5).
- **FR-011**: Algorithm parameters MUST come only from the server's own command line, never from
  messages (P3).

**Command line (User Story 4)**

- **FR-012**: An `algo-server` command MUST accept `--port` (default 5000), `--host` (default all
  interfaces), `--algo`, `--no-priority` and `--no-capacity`.
- **FR-013**: On start, the server MUST print one line with its address and algorithm. It MUST log
  each connection's open and close (with the number of requests answered) and each message
  problem.
- **FR-014**: Invalid options or an unavailable port MUST stop the command with a clear message and
  a non-zero exit code. Ctrl+C MUST stop it cleanly with exit code 0.
- **FR-015**: The server MUST also be usable from code (start on a given port, report the actual
  port, stop on request), so tests and later features can run it in the background.

### Key Entities

- **Connection session**: one simulator connection: its line buffer, its algorithm instance and its
  counters.
- **Algorithm choice**: the algorithm name and its switches, fixed when the server starts.
- **Contract messages**: config, `ElevatorState`, `Request` in; `Response` out.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All shared vectors give their expected replies over a real local connection.
- **SC-002**: After any sequence of malformed or unexpected lines, the next valid request is
  answered correctly, 100% of the time in tests.
- **SC-003**: A reply arrives within 50 ms of sending a request on the local machine (one decision
  with 4 elevators × 20 passengers).
- **SC-004**: Ten consecutive connections each start fresh: the same scenario gives the same
  replies every time.
- **SC-005**: The shared per-connection handling passes its tests on both CPython and MicroPython.

## Assumptions

- The simulator is the client and the algorithm is the server (D13). The simulator's timeout and
  failure counting (D10) belong to feature 005.
- A request the algorithm cannot answer gets no reply. Sending an invalid reply would also count
  as a failure in the simulator, but staying silent keeps the server from inventing an answer
  (P2).
- No authentication or encryption: the server runs on the local machine or on the ESP32's private
  WiFi network (D12).
- The ESP32 firmware itself (WiFi, LED, MicroPython sockets) is feature 008.
- The contract files in `contracts/` are used as-is and never modified (P1).
