# Data Model: ESP32 Algorithm over WiFi

No new contract data. The board receives and sends the contract messages unchanged (D13).

## Settings (`firmware/esp32/settings.py`)

| Field | Value | Notes |
|---|---|---|
| `SSID` | `"Elevator-ESP32"` | D12 |
| `PASSWORD` | `"elevator123"` | D12, not a secret |
| `PORT` | `5000` | D12 |
| `ALGORITHM` | `"smart"` | a key of `elevator_core.allocation.ALGORITHMS` (FR-003) |
| `LED_PIN` | `2` | the DevKit's on-board LED |
| `GC_EVERY` | `20` | requests between memory collections (R3) |
| `MEM_EVERY` | `100` | requests between free-memory lines (FR-007) |

## Connection counts

`serve_connection` returns `(requests, answered)`: request lines seen and responses sent. Both are
logged when the connection ends.

## Check result (`run_checks.py`)

| Field | Meaning |
|---|---|
| `number` | the hardware checklist number: 3, 4, 5 or 8 |
| `name` | e.g. "Vectors over WiFi" |
| `passed` | `True` / `False` / `None` (skipped) |
| `detail` | the measured numbers, e.g. "14 passed, 0 failed, 6 skipped" |

## Check report

A Markdown file, `report-YYYYMMDD-HHMMSS.md`, with:
- the date, the address and the firmware commit (`git rev-parse --short HEAD`, or `unknown`);
- one line per check;
- a ready Results Log row for `docs/testing/hardware-checklist.md`.
