# Tasks: ESP32 Algorithm over WiFi

**Input**: design documents in `specs/008-esp32/`

**Tests**: TDD (constitution V). The server loop's tests come before the code.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [X] T001 Record D23 (firmware gap rules) and close D11's open point in `docs/design/decisions.md`; update `docs/design/low-level-design.md` §5
- [X] T002 [P] Add the `esp32` extra (`mpremote`, `esptool`) to `pyproject.toml` and ignore `tests/hardware/reports/` in `.gitignore`
- [X] T003 [P] Create `firmware/esp32/settings.py` with the fields in `data-model.md` (Settings)

## Phase 2: User Story 1 - Run the simulation against the ESP32 (P1) 🎯 MVP

**Goal**: the firmware serves the contract protocol; a full run equals the PC run.

**Independent Test**: simulate against `local.py` and compare with the in-process PC run.

- [X] T004 [US1] Write fake-socket tests in MicroPython style in `tests/unit/firmware/test_fw_server.py`: replies in order, split lines, bad line skipped and logged, counts, fresh allocator per connection, LED on and off, an `OSError` ends only that connection, memory line every `MEM_EVERY` requests
- [X] T005 [US1] Implement `open_listener`, `serve_connection` and `serve_forever` in `firmware/esp32/server.py` (research R1) until T004 passes; add the module to `tests/mpy_runner.py`
- [X] T006 [US1] Implement `firmware/esp32/local.py` (R4)
- [X] T007 [US1] Write `tests/integration/test_firmware_local.py`: under MicroPython (if installed) and CPython, a full simulation equals the in-process run, two runs in a row are both correct, and a bad option exits with 2
- [X] T008 [US1] Implement `firmware/esp32/board.py` (R2) and `firmware/esp32/main.py`
- [X] T009 [US1] Install MicroPython in the CPython CI job in `.github/workflows/tests.yml`

## Phase 3: User Story 2 - Check the board automatically (P2)

**Goal**: checks 3, 4, 5 and 8 in one command.

**Independent Test**: run it against `local.py`, then against a closed port.

- [X] T010 [US2] Write `tests/integration/test_run_checks.py`: all checks pass against `local.py` (short durations), a report is written, an unreachable address gives exit 1 and one line, and check 4 fails when the board runs another algorithm
- [X] T011 [US2] Implement `tests/hardware/run_checks.py` (R5); rewrite `tests/hardware/README.md`

## Phase 4: User Story 3 - Prepare the board (P3)

- [X] T012 [US3] Implement `scripts/esp32_upload.sh` (R6) with a dry-run test in `tests/unit/firmware/test_upload_script.py`

## Phase 5: Polish

- [X] T013 [P] README: the ESP32 demo, the one-time setup and the checks; `docs/testing/hardware-checklist.md` points to the real commands
- [X] T014 Run `scripts/test_all.sh` and the quickstart, and fill in the quickstart results

## Dependencies

T001–T003 → T004 → T005 → T006 → T007; T008 and T009 after T005; T010 → T011 after T006;
T012 after T003; T013 and T014 last.
