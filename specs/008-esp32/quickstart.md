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

## Results

Filled after implementation.
