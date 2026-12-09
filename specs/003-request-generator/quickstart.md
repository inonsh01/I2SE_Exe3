# Quickstart: Request Generator (003)

CLI: [contracts/cli.md](contracts/cli.md). Library: [contracts/generator-api.md](contracts/generator-api.md).

## Setup

Run `pip install -e ".[dev]"` again. This registers the new `generate` command.

## Validation scenarios

| # | Run | Expected |
|---|---|---|
| 1 | `pytest tests/unit/generator` | All generator tests pass |
| 2 | `generate --config contracts/example.config.json --out /tmp/r1.csv` | Summary line: pattern `up_peak` (office), 21.6/min. Expected about 1,296; measured with seed 42: **1,227** |
| 3 | Repeat scenario 2 into `/tmp/r2.csv`, then `cmp /tmp/r1.csv /tmp/r2.csv` | No difference (SC-002) |
| 4 | `python -c "from contract_io import load_config, read_requests; c = load_config('contracts/example.config.json'); print(len(read_requests('/tmp/r1.csv', c)))"` | Same count as the summary (SC-001) |
| 5 | `generate --config contracts/example.config.json --pattern lunch --duration 300 --out /tmp/l.csv` | About 54 requests (10.8/min × 5); measured with seed 42: **45** (a 5-minute sample varies a lot) |
| 6 | `generate --config contracts/example.config.json --pattern nope` | `generate: error: …` naming the pattern, exit code 2, no file |
| 7 | `scripts/test_all.sh` | Everything passes |
