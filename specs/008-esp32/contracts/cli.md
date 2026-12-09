# CLI and Log Contract: ESP32 Algorithm over WiFi

## Board log (USB, viewed with `mpremote`)

```
micropython 1.29.0 on esp32
access point Elevator-ESP32 at 192.168.4.1
listening on 192.168.4.1:5000 (smart)
connection from 192.168.4.2:50123
mem free 84512 after 100 requests
protocol error: <message>
connection from 192.168.4.2:50123 closed: 1300 requests, 1300 answered
```

`local.py` prints the same lines (its first line names the PC's interpreter), without the access point line and the memory line when the
platform has no `gc.mem_free`.

## `micropython firmware/esp32/local.py [--port N] [--algo NAME]`

Also runs as `python firmware/esp32/local.py`. Default port 5000, default algorithm from
`settings.py`. It listens on 127.0.0.1. Exits with 2 on a bad option.

## `python tests/hardware/run_checks.py --host H [options]`

| Option | Default | Meaning |
|---|---|---|
| `--host` | required | board address, normally `192.168.4.1` |
| `--port` | `5000` | |
| `--config` | `contracts/example.config.json` | building for checks 4 and 8 |
| `--algo` | `smart` | the board's algorithm, for check 3 and the PC run of check 4 |
| `--duration` | `600` | seconds of requests for check 4 |
| `--long-duration` | `3600` | seconds of `up_peak` for check 8 |
| `--skip-long` | off | skip check 8 |
| `--reports` | `tests/hardware/reports` | where the report and run files go |

Output, one line per check:

```
✓ 3 Vectors over WiFi: 14 passed, 0 failed, 6 skipped (other algorithm or settings)
✓ 4 Full run identical to PC: 193 requests, output.csv identical
✓ 5 Response time: average 41 ms, maximum 310 ms
✓ 8 Long run: 1312 requests, 0 failed
report: tests/hardware/reports/report-20261209-153000.md
```

Exit codes: 0 when every check that ran passed. 1 when a check failed or the address is unreachable
(`run_checks: cannot connect to H:P (reason)`). 2 for invalid options.

## `scripts/esp32_upload.sh [--dry-run] [--port DEVICE]`

`--dry-run` prints the files and their places on the board, and exits with 0 without touching a
board. Otherwise it needs `mpremote` (`pip install -e ".[esp32]"`), copies the files, and resets
the board. It exits with 1 with a message if `mpremote` is missing or the copy fails.
