# Quickstart: ESP32 Algorithm over WiFi

## Without a board (what CI runs)

| # | Command | Expected |
|---|---|---|
| 1 | `pytest tests/unit/firmware tests/integration/test_firmware_local.py tests/integration/test_run_checks.py` | all pass |
| 2 | `micropython tests/mpy_runner.py` | includes the `test_fw_server` tests, all `PASS` |
| 3 | `micropython firmware/esp32/local.py --port 5055` and in another terminal `simulate --config contracts/example.config.json --requests R --algo 127.0.0.1:5055 --out a.csv` | the run completes. `a.csv` equals the run against `algo-server`. |
| 4 | `python tests/hardware/run_checks.py --host 127.0.0.1 --port 5055 --long-duration 600` | four ✓ lines and a report |
| 5 | `scripts/esp32_upload.sh --dry-run` | lists `elevator_core/*.py`, `settings.py`, `server.py`, `board.py` and `main.py` |

## With the board

Follow `docs/testing/hardware-checklist.md`: flash once, upload, power, connect to
`Elevator-ESP32`, run `run_checks.py --host 192.168.4.1`, then do the manual checks.

## Results (2026-12-09, macOS, MicroPython 1.29, no board)

| # | Result |
|---|---|
| 1 | 440 pytest pass in total (firmware unit, board with fakes, upload script, firmware runs, check command) |
| 2 | 117 MicroPython tests pass, including 13 `test_fw_server` tests |
| 3 | A 10-minute `up_peak` run on the MicroPython firmware equals the PC run byte for byte |
| 4 | Default durations: ✓ 3 (7 passed, 7 skipped), ✓ 4 (276 requests, identical), ✓ 5 (average 0.4 ms, maximum about 1 ms on localhost), ✓ 8 (7,059 requests, 0 failed, 3 s) |
| 5 | Lists the 4 core files and `settings.py`, `server.py`, `board.py` and `main.py`. Without a board, the real upload stops with "no device found" and a clear message. |

Not run here: anything on a real ESP32 (WiFi, LED, single-precision floats, real response times).
Those are the hardware checklist's job.
