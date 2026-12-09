# Quickstart: Analysis and Run Checker

Prerequisites: `pip install -e ".[dev]"` (installs matplotlib), and features 003–005.

1. Make a run with each algorithm:
   ```bash
   generate --config contracts/example.config.json --duration 600 --out requests.csv
   algo-server --port 5000 &
   simulate --config contracts/example.config.json --requests requests.csv --algo localhost:5000 --out smart.csv --errors smart.log
   kill %1; algo-server --port 5000 --algo nearest &
   simulate --config contracts/example.config.json --requests requests.csv --algo localhost:5000 --out nearest.csv --errors nearest.log
   kill %1
   ```
2. Check both runs: `check-run --config contracts/example.config.json --requests requests.csv --output smart.csv --errors smart.log`. Expect every rule PASS, rule 8 not checked, and exit 0. Same for nearest.
3. Metrics: `analyze --config contracts/example.config.json --output smart.csv --errors smart.log`. Expect the table, and full arrivals equal to the retries printed by `simulate`.
4. Compare and chart: `analyze --config … --output smart.csv --errors smart.log --compare nearest.csv --compare-errors nearest.log --charts charts`. Expect two columns plus change, and three PNG files.
5. Break a file on purpose (delete one `DROPOFF` row) and run `check-run` again. Expect rule 1 FAIL and exit 1.
6. `pytest tests/invariants` runs the randomized scenarios. `INVARIANT_SCENARIOS=200 pytest tests/invariants` runs more.
