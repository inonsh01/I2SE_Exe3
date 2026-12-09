# Implementation Plan: ESP32 Algorithm over WiFi

**Branch**: `008-esp32` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/008-esp32/spec.md`

## Summary

`firmware/esp32/` is the MicroPython code that runs on the board (D11, D12, D14):

- `server.py`: a platform-neutral server loop. It accepts one connection at a time and feeds the
  bytes to the shared `StreamSession`, the same object the PC server uses (research R1).
- `board.py`: the board-only parts, the WiFi access point and the LED (R2).
- `settings.py`: every constant in one file (network, port, algorithm, LED pin, memory report).
- `main.py`: starts the access point and the LED, then serves forever. MicroPython runs it on
  power-up.
- `local.py`: runs the same server loop on the PC, under the MicroPython Unix port or CPython
  (R4). The tests use it to run whole simulations against the firmware without a board.

The hardware checks 3, 4, 5 and 8 are automated by `tests/hardware/run_checks.py` (R5). The board
is prepared with `scripts/esp32_upload.sh` (R6).

## Technical Context

**Language/Version**: MicroPython 1.2x on the board. MicroPython Unix port and CPython ≥ 3.11 on
the PC (CI uses 3.12).

**Primary Dependencies**:
- `elevator_core` (unchanged): `allocation.ALGORITHMS`, `protocol.StreamSession`.
- Board only: MicroPython's `network`, `machine`, `gc`.
- PC tools: `simulator`, `generator`, `contract_io` (for the checks), and the optional `mpremote`
  and `esptool` (new `esp32` extra) for the upload and flashing.

**Storage**: the check command writes a dated report and the run files under
`tests/hardware/reports/` (ignored by git).

**Testing**: pytest (CPython).
- Server loop unit tests with fake sockets, written in the MicroPython-compatible style and also
  run by `tests/mpy_runner.py`.
- Integration tests: `local.py` under MicroPython and CPython, a full simulation against it, and
  `run_checks.py` against it.
- The real board is checked by hand with the hardware checklist.

**Target Platform**: ESP32 DevKit (board). macOS/Linux PC. CI on Ubuntu, without a board.

**Project Type**: embedded firmware + PC tools.

**Performance Goals**: on the board, average response < 300 ms and maximum < 2 s (T5).

**Constraints**:
- The firmware uses only the MicroPython subset.
- The board has about 100 KB of free heap, so memory is reclaimed regularly (R3).
- No change to the contract, the shared core or the simulator.

**Scale/Scope**: 5 firmware files (about 250 lines), a check script (about 250 lines), an upload
script, and 3 test modules.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|---|---|---|
| I. Contract immutable | The firmware speaks the contract messages unchanged (D13). | ✅ |
| II. Any compliant algorithm runs | The board is just another algorithm server at an address. | ✅ |
| III. Simulator inputs contract-only | The simulator is not changed. It is given `--algo 192.168.4.1:5000`. | ✅ |
| IV. One allocation core | The board runs `elevator_core` unchanged. A full run on the firmware loop must equal the PC run (SC-001). | ✅ |
| V. Design before code, tests | Spec → plan → tasks. The server loop is tested first (TDD). Board-only code is checked with the hardware checklist. | ✅ |

Re-check after design: no change. ✅

## Project Structure

```text
specs/008-esp32/  spec, plan, research, data-model, quickstart, tasks, checklists/, contracts/
firmware/esp32/
├── settings.py      SSID, password, port, algorithm, LED pin, memory report interval
├── server.py        open_listener, serve_connection, serve_forever (platform-neutral)
├── board.py         start_access_point, Led (ESP32 only)
├── main.py          runs on power-up: access point, LED, serve forever
└── local.py         the same server on the PC (MicroPython Unix port or CPython)
scripts/esp32_upload.sh     copy elevator_core + firmware to the board with mpremote
tests/
├── unit/firmware/test_fw_server.py        fake sockets, MicroPython style (also in mpy_runner)
├── integration/test_firmware_local.py     simulate against local.py, identical output
├── integration/test_run_checks.py         run_checks.py against local.py
└── hardware/run_checks.py                 checks 3, 4, 5, 8 against an address
```

**Structure Decision**: the firmware folder is the one named in D14. The board's filesystem root
gets `elevator_core/` and the firmware files, so the imports are the same as on the PC.

## Complexity Tracking

No violations.
