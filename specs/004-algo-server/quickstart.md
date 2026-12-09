# Quickstart: Algorithm Server (004)

CLI: [contracts/cli.md](contracts/cli.md). Library: [contracts/server-api.md](contracts/server-api.md).

## Setup

Run `pip install -e ".[dev]"` again. This registers the new `algo-server` command.

## Validation scenarios

| # | Run | Expected |
|---|---|---|
| 1 | `pytest tests/integration tests/unit/algo_server` | All pass |
| 2 | `micropython tests/mpy_runner.py` | `test_protocol` (including StreamSession) passes on MicroPython |
| 3 | `algo-server --port 5050` | `listening on 0.0.0.0:5050 (smart)` |
| 4 | With scenario 3 running: `printf '%s\n' "$(cat contracts/example.config.json \| tr -d '\n')" '{"request_id":"R1","time_s":3.1,"src":0,"dst":7}' \| nc -q1 localhost 5050` (on macOS: `nc -w1`) | One line, `{"request_id": "R1", "elevator_id": "E1"}` (checked by hand). The server logs `connection from …` and `closed: 1 requests, 1 answered` |
| 5 | Ctrl+C on scenario 3 (in the foreground: a background job started from a script ignores SIGINT) | `stopped`, exit code 0. Also covered by the subprocess test |
| 6 | `algo-server --algo nearest --no-priority` | Error saying the switch applies to smart only, exit code 2 |
| 7 | Start two servers on the same port | The second fails with `cannot listen on`, exit code 1 |
| 8 | `scripts/test_all.sh` | Everything passes |
