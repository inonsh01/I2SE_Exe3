---
description: "Task list for feature 004 Algorithm Server"
---

# Tasks: Algorithm Server

**Input**: Design documents from `specs/004-algo-server/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required. Constitution principle V and decision T1 mandate TDD. Every test task MUST be
written first and MUST fail before its implementation task starts.

**Organization**: Tasks are grouped by user story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: The user story the task belongs to (US1–US4)

## Path Conventions

- The shared piece goes in `src/elevator_core/protocol.py`. Its tests go in
  `tests/unit/core/test_protocol.py` and use the MicroPython style (plain functions and `assert`).
  That module is already in `tests/mpy_runner.py`.
- PC code goes in `src/algo_server/`.
- Integration tests go in `tests/integration/` (pytest). Every server binds port 0, so tests never
  clash over ports.

---

## Phase 1: Setup

- [X] T001 Create the `src/algo_server/` skeleton (`__init__.py`, `server.py`, `cli.py`,
  `__main__.py`, docstrings only). Add `algo-server = "algo_server.cli:main"` to
  `[project.scripts]` in `pyproject.toml`, then reinstall the editable package.
- [X] T002 [P] Create `tests/integration/server_fixtures.py`:
  - `running_server(factory, log=None)`: a context manager. It binds `TcpAlgorithmServer` on
    `127.0.0.1:0`, runs `serve_forever` in a daemon thread, yields the server, then calls `stop()`,
    joins the thread and calls `close()`.
  - `LineClient(address)`: a socket with `TCP_NODELAY` and a 5 s timeout. It offers
    `send(msg)` (encoded JSON line), `send_raw(bytes)`, `read_line() -> dict` (reassembled with
    `LineBuffer`), `expect_silence(seconds=0.2)` (asserts nothing arrives) and `close()`.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: the shared per-connection handling used by the server and later by the firmware.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T003 Write failing tests in `tests/unit/core/test_protocol.py`, StreamSession section,
  using a stub allocator that always answers `E1`:
  - A config and a state report give `b""`. A request gives exactly
    `encode({"request_id": "R1", "elevator_id": "E1"})`.
  - A request split over three chunks is answered once, on the last chunk.
  - Two requests in one chunk give both replies, in order, as one `bytes` value.
  - `\r\n` endings and empty lines are handled.
  - A malformed line between two requests: `on_error` is called once, and both requests are still
    answered.
  - The counters: `requests` counts requests received and `answered` counts replies. With an
    allocator that raises, `requests` is 1 and `answered` is 0.
  - `close()` with a partial line calls `on_error` once and clears it. `close()` with nothing
    left calls nothing.

  Fields follow data-model.md StreamSession.requests and StreamSession.answered.
- [X] T004 Implement `StreamSession` in `src/elevator_core/protocol.py`, per research R1 and
  data-model.md StreamSession (MicroPython subset). `T003` must pass on CPython
  (`pytest tests/unit/core/test_protocol.py`) and on MicroPython (`micropython
  tests/mpy_runner.py`).

**Checkpoint**: the shared handling works on both runtimes.

---

## Phase 3: User Story 1 - Answer assignment requests over the network (Priority: P1) 🎯 MVP

**Goal**: a working TCP server that replies to requests.

**Independent Test**: replay every shared vector over a real socket.

- [X] T005 [US1] Write failing tests in `tests/integration/test_algo_server.py`, protocol section:
  - With a smart server: the contract example config, two state reports, then request `R1`
    give exactly one reply with `request_id` `R1` and an `elevator_id` of `E1` or `E2`. Nothing
    comes back for the config or the state reports (`expect_silence`).
  - **Every shared vector** (parametrized over `tests/vectors/*.json`): run a server whose factory
    builds `ALGORITHMS[vector["algorithm"]](**params)`, send all messages, and read
    `len(expected)` replies. They must equal `expected` (SC-001).
  - The example config sent one byte at a time, then a request, gives one correct reply
    (FR-004).
  - The config, the states and the request sent in a single `send_raw` give one reply.
- [X] T006 [US1] Implement `TcpAlgorithmServer` in `src/algo_server/server.py`, per research R2
  and R4 and data-model.md TcpAlgorithmServer.allocator_factory, TcpAlgorithmServer.address and
  TcpAlgorithmServer.log:
  - `bind`: `SO_REUSEADDR`, `listen(5)`, accept timeout 0.2 s.
  - `serve_forever`: accept, set `TCP_NODELAY` and a 0.2 s timeout, create a new
    `StreamSession(factory(), on_error=log-with-prefix)`, then loop recv → `feed` → `sendall`.
    Log the open and the close with the counters.
  - `stop` and `close`.

  Export it from `__init__.py`. `T005` must pass.

**Checkpoint**: MVP. A simulator can get assignments over TCP.

---

## Phase 4: User Story 2 - Robust sessions (Priority: P2)

**Goal**: errors never end a session, and each connection starts fresh.

**Independent Test**: bad lines, disconnects and reconnects.

- [X] T007 [US2] Write failing tests in `tests/integration/test_algo_server.py`, robustness
  section:
  - Garbage (`b"not json\n"`), `b"[1,2]\n"`, `{"hello": 1}` and a Response-shaped message, each
    followed by a valid request: every valid request is answered. The log holds one
    `protocol error` per bad line (SC-002).
  - A request before any config, then a config and a request: the first gets no reply and is
    logged, the second is answered.
  - An unanswerable request (two-gap config from `test_nearest`) gets no reply, and the next
    valid request is answered.
  - A client that closes in the middle of a line: the log mentions the dropped data, and a new
    client is served.
  - A client that connects and closes without sending anything: the server keeps serving.
  - **Fresh allocator:** 10 consecutive connections replaying the `smart-worked-example` vector
    each give the expected replies (SC-004). A factory that counts its calls was called 10 times.
  - **One at a time:** while client A is connected, client B sends a request and gets no reply
    within 0.3 s. After A closes, B gets its reply (FR-008).
  - The close log line reports `N requests, M answered` with the right numbers.
- [X] T008 [US2] Make `T007` pass in `src/algo_server/server.py`: handle `ConnectionResetError`
  and `BrokenPipeError`, call `StreamSession.close()` on every disconnect, and log the connection
  that closed with no data.

**Checkpoint**: robust, independent sessions.

---

## Phase 5: User Story 3 - Choosing the algorithm (Priority: P3)

**Goal**: smart (with switches) or nearest, fixed at start.

**Independent Test**: factory outputs and the replies per algorithm.

- [X] T009 [P] [US3] Write failing tests in `tests/unit/algo_server/test_algo_server_choice.py`:
  - `make_allocator()` returns a `SmartAllocator` with priority and capacity on, and returns a new
    object on each call.
  - `make_allocator("nearest")` returns a `NearestAllocator`.
  - `make_allocator("smart", use_priority=False)` and `use_capacity=False` set the switches.
  - `make_allocator("nearest", use_priority=False)` raises `ValueError`.
  - `make_allocator("best")` raises `ValueError`.
  - `describe` gives `smart`, `smart, no priority`, `smart, no capacity`,
    `smart, no priority, no capacity` and `nearest`.

  Fields follow data-model.md "Algorithm choice".name, .use_priority and .use_capacity.
- [X] T010 [US3] Implement `make_allocator` and `describe` in `src/algo_server/server.py` per
  research R3. Export `make_allocator`. `T009` must pass.

---

## Phase 6: User Story 4 - Command-line use (Priority: P4)

**Goal**: the `algo-server` command from [contracts/cli.md](contracts/cli.md).

**Independent Test**: call `main` and run a subprocess.

- [X] T011 [P] [US4] Write failing tests in `tests/unit/algo_server/test_algo_server_cli.py`:
  - `--algo nearest --no-priority` exits with code 2, and stderr mentions smart only.
    `--algo best` exits with code 2.
  - A busy port (hold a listening socket on port 0 and pass its port) makes `main` return 1, with
    `cannot listen on` on stderr.
  - Subprocess `python -m algo_server --port 0 --host 127.0.0.1`:
    - its first stdout line matches `listening on 127.0.0.1:<port> (smart)`;
    - a client connects to that port and gets a reply;
    - after SIGINT, the process exits with code 0 and printed `stopped`.
  - `--help` exits with code 0.
- [X] T012 [US4] Implement `main` in `src/algo_server/cli.py` and `src/algo_server/__main__.py`,
  per research R5. `T011` must pass.

**Checkpoint**: all user stories are done.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T013 [P] Add a latency test in `tests/integration/test_algo_server.py`. Load a smart server
  with 4 elevators and about 20 assigned passengers (reuse the performance scenario from
  `tests/unit/test_allocation_performance.py`), then measure the request → reply round trip.
  The median of 20 requests must be under 50 ms (SC-003).
- [ ] T014 [P] Replace `tests/integration/README.md` with a description of the integration
  tests. Update `README.md`: the status (004 done), a "Running the algorithm server" section, and
  the spec link in the layout table. Add `StreamSession` to the core API contract notes in
  `specs/004-algo-server/contracts/server-api.md` if anything changed.
- [ ] T015 Run every scenario in [quickstart.md](quickstart.md) by hand and run
  `scripts/test_all.sh`. Fix any mismatch, and record the real reply in scenario 4.

---

## Dependencies & Execution Order

- **Setup (T001–T002)** → **Foundational (T003–T004)** → **US1 (T005–T006)**.
- **US2 (T007–T008)** depends on US1 (it shares the server file).
- **US3 (T009–T010)** depends only on the foundation. It edits `server.py`, so it runs after
  `T008`.
- **US4 (T011–T012)** needs US1 and US3.
- **Polish** comes last.

### Parallel Opportunities

- `T002` alongside `T001`.
- `T009` and `T011` (test files) can be written while US2 is being implemented.
- `T013` and `T014` alongside each other.

## Implementation Strategy

1. **MVP:** Phases 1–3 give a server that answers vectors over TCP. Commit.
2. Add US2, US3 and US4, committing after each story.
3. Polish, update the README, then push and open a PR.
