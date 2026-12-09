# Quickstart: Simulator (005)

CLI: [contracts/cli.md](contracts/cli.md). Library: [contracts/simulator-api.md](contracts/simulator-api.md).

## Setup

Run `pip install -e ".[dev]"` again. This registers `simulate`.

## Validation scenarios

| # | Run | Expected |
|---|---|---|
| 1 | `pytest tests/unit/simulator tests/integration` | All pass |
| 2 | Terminal A: `algo-server --port 5050`. Terminal B: `generate --config contracts/example.config.json --duration 600 --out /tmp/r.csv` | `/tmp/r.csv` written |
| 3 | `simulate --config contracts/example.config.json --requests /tmp/r.csv --algo localhost:5050 --out /tmp/o.csv --errors /tmp/e.log` | Summary with 0 failed. `/tmp/o.csv` has 3 rows per completed request |
| 4 | Run scenario 3 again into `/tmp/o2.csv`, then `cmp /tmp/o.csv /tmp/o2.csv` | Identical |
| 5 | Restart the server with `--algo nearest` and repeat scenario 3 | A different `output.csv`, still complete |
| 6 | Stop the server, then repeat scenario 3 | `cannot connect`, exit code 1 |
| 7 | `simulate --config contracts/example.config.json --requests tests/fixtures/requests/valid.csv --algo nope` | Error about `--algo`, exit code 2 |
| 8 | `scripts/test_all.sh` | Everything passes |

## Recorded results (2026-12-09, macOS, seed 42)

- Scenario 2: 193 requests generated.
- Scenario 3 (smart): `simulated 276 requests (83 retries), 0 failed, in 0.1 s`. Response time:
  min 0.1 ms, avg 0.1 ms, max 0.3 ms.
- Scenario 4: the two files are identical.
- Scenario 5 (nearest): `simulated 699 requests (506 retries)`, and the output differs from smart.
- Scenarios 6 and 7: `cannot connect` with exit code 1, and the `--algo` error with exit code 2.
- One hour of `up_peak` over TCP (the test): 1,227 passengers and 5,832 retries in 1.7 s.
- The many retries are real overload. At 21.6 requests per minute the two elevators of the
  example building can carry only about 700 people an hour. This is worth discussing in the
  conclusions.
