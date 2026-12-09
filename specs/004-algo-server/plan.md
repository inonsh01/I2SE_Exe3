# Implementation Plan: Algorithm Server

**Branch**: `004-algo-server` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-algo-server/spec.md`

## Summary

Put the shared allocation core behind a TCP server, so simulators can ask for assignments over the
network (D13). The work has two parts:

- **`StreamSession`** in `elevator_core.protocol`: the per-connection handling, bytes in → reply
  bytes out. It follows the MicroPython subset, so the ESP32 firmware (feature 008) reuses it
  unchanged (research R1).
- **`algo_server`** (PC): `TcpAlgorithmServer` serves one connection at a time and creates a
  fresh allocator per connection. It comes with the `algo-server` command (`--host --port --algo
  --no-priority --no-capacity`).

The shared vectors are replayed over real sockets as the main end-to-end test.

## Technical Context

**Language/Version**:
- Python ≥ 3.11 (CI uses 3.12).
- MicroPython 1.2x for `StreamSession`.

**Primary Dependencies**: the standard library only (`socket`, `argparse`, `threading` in tests).
It reuses `elevator_core.protocol` and `elevator_core.allocation`.

**Storage**: none.

**Testing**:
- pytest for unit, integration and CLI tests.
- `tests/mpy_runner.py` for `StreamSession` on MicroPython.

**Target Platform**: PC (macOS/Linux). The shared piece also targets the ESP32.

**Project Type**: Network service + CLI.

**Performance Goals**: reply within 50 ms locally for 4 elevators × 20 passengers (SC-003).

**Constraints**:
- Exact contract messages on the wire (P1).
- An error must never end the session (D10).
- One connection at a time (FR-008).

**Scale/Scope**: about 40 lines added to `protocol.py`, an `algo_server` package (about 150
lines), 3 test modules.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|---|---|---|
| I. Contract immutable | Only contract messages cross the wire, recognized by shape (D13). No envelope or extra fields. | ✅ |
| II. Any compliant algorithm runs | The server is exactly the interface any team's algorithm offers: TCP, one JSON per line. Errors are logged and never end a session. | ✅ |
| III. Simulator inputs contract-only | Algorithm switches are server command-line options, never part of the simulator's inputs or of messages (FR-011). | ✅ |
| IV. One core, two targets | `StreamSession` lives in the shared core, follows the MicroPython subset, and is tested on both runtimes. Only socket code is platform-specific. | ✅ |
| V. Design first, test-first, CI gate | Tests are written first. The vectors over TCP and the integration tests run in the existing CI jobs. | ✅ |

**Result:** no violations.

**Post-design re-check:** `StreamSession` is an addition to the 001 core API, not a change. The
data model adds no contract fields. Still ✅.

## Project Structure

### Documentation (this feature)

```text
specs/004-algo-server/
├── plan.md
├── research.md          # R1–R6
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── server-api.md
│   └── cli.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
src/elevator_core/protocol.py      # + StreamSession (MicroPython subset)
src/algo_server/
├── __init__.py                    # exports TcpAlgorithmServer, make_allocator
├── server.py                      # make_allocator, describe, TcpAlgorithmServer
├── cli.py                         # main(argv) -> exit code
└── __main__.py                    # python -m algo_server
tests/unit/core/test_protocol.py   # + StreamSession tests (both runtimes)
tests/unit/algo_server/
├── test_algo_server_choice.py     # make_allocator, describe
└── test_algo_server_cli.py        # options, busy port, SIGINT (pytest)
tests/integration/
├── README.md                      # placeholder replaced with real content
├── server_fixtures.py             # background server + line client
└── test_algo_server.py            # vectors over TCP, robustness, reconnects, latency
pyproject.toml                     # + [project.scripts] algo-server
```

**Structure Decision**:
- Follows D14: `algo_server` is a thin PC wrapper, and the shared piece goes in `elevator_core`.
- Integration tests go in `tests/integration/`, as in testing-strategy §2.4.

## Complexity Tracking

No violations to justify.
