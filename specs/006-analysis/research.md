# Research: Analysis and Run Checker

Design decisions already made (D4, D10, D16, D18, T2, Metrics) are not repeated. New gap rules are
in D21. This file records how the feature is built.

## R1 – Linking attempts into journeys

- **Decision:** an ID of the form `X-n` (n an integer ≥ 2) is attempt n of passenger `X` when `X`
  is also an ID in the run (in `output.csv`, `errors.log` or `requests.csv`). Any other ID is its
  own passenger. Attempts are ordered by n.
- **Why:** a retry exists only after its earlier attempt was assigned (D4, D20), so the base ID is
  always in the run. Checking that the base exists keeps an ID such as `ROOM-2` from another team
  from being split by mistake.
- **Alternatives:** linking by `src`/`dst` and times (fragile, and not needed for our naming).

## R2 – Statistics

- **Decision:** `Stat(avg, p95, max)`. p95 uses the nearest-rank method: sort the n values and take
  the value at position ceil(0.95 n) (1-based). Empty input → no statistics (`None`).
- **Why:** nearest rank always returns a value that actually occurred and needs no interpolation
  choice. It is easy to check by hand.

## R3 – Charts

- **Decision:** matplotlib (D16) with the non-interactive `Agg` backend, imported only inside
  `analysis.charts`, so metrics and the checker work without a display. matplotlib is added to the
  package dependencies (CI installs it with `pip install -e ".[dev]"`).
- **Charts:**
  - `wait_histogram(run, path)`: waiting time of delivered passengers, 30 bins, with the average
    and the p95 marked;
  - `compare_bars(runs, path)`: average and p95 of waiting, travel and total time, one bar group
    per metric, one color per run.
- **Format:** PNG, fixed size and DPI. Tests check the PNG signature and that each file is not
  empty. The pixels are not compared.

## R4 – Checker structure

- **Decision:** `check_run(config, requests, output_path, errors_path=None) → CheckReport`. Rule 9
  runs first, on the raw lines (exact header, 3 decimals, field types, known events) and through
  the contract reader. If the file cannot be read, the other rules are reported as not checked.
  Rules 1–7 are separate functions over the parsed rows, each returning violation strings. Rule 8
  is always "not checked" (D21).
- **Why:** one function per rule gives one test per rule (SC-002), and other teams get a precise
  message.

## R5 – Rules in detail

| # | Check (tolerance ε = 0.002 s) |
|---|---|
| 1 | For each request: its chain ends in `DROPOFF`; or its last attempt is in `errors.log`; or the request itself is in `errors.log` with no rows. An attempt without `PICKUP` must be followed by a retry or be in `errors.log`. An attempt with `PICKUP` must have `DROPOFF` and be the last one. |
| 2 | Per attempt, each event at most once and `ASSIGN ≤ PICKUP ≤ DROPOFF` (± ε). The first attempt's `ASSIGN` equals the request time; a retry's `ASSIGN` is not before the previous attempt's `ASSIGN`. |
| 3 | `src`/`dst` in each row equal the request's; `ASSIGN` and `PICKUP` at `src`, `DROPOFF` at `dst`; the elevator exists and serves `src` and `dst`. |
| 4 | All rows of one attempt use one elevator (a retry may use another). |
| 5 | Per elevator, rows grouped by time; in each group drop-offs before pickups; on-board count never above `max_persons` and never below 0. |
| 6 | Per elevator, `PICKUP`/`DROPOFF` rows grouped into stops by time; consecutive stops at different floors are at least `door_close_s + travel_time(distance) + door_open_s − ε` apart (D6–D8, `elevator_core.rules`). |
| 7 | Per elevator, no two `PICKUP`/`DROPOFF` rows at the same time (± ε) on different floors. |
| 9 | Exact header; every `time_s` with exactly 3 decimals (D18); integer floors; event in `ASSIGN`/`PICKUP`/`DROPOFF`. |

Warnings: rows whose passenger is not a request (D21).

## R6 – Randomized scenarios

- **Decision:** `tests/invariants/scenarios.py` builds a random valid config from a seed:
  - 2–4 elevators and 6–25 floors, some with basements;
  - each elevator serves the lobby and a random range or list of floors;
  - random capacities, speeds and door times;
  - a random pattern and 120–600 s of requests.

  Each scenario runs in-process with the smart or nearest algorithm and is checked. CI runs 24
  scenarios. The environment variable `INVARIANT_SCENARIOS` raises the count locally.
- **Rule 8:** every fourth scenario is run twice and compared byte for byte.
- **Why:** fixed seeds keep failures reproducible (the failing seed is in the test name).

## R7 – Comparison

- **Decision:** `compare(runs)`, where runs is a dict from label to `RunData`, gives rows of
  (metric, value per run, change in % vs the first run). "Same passengers" means equal sets of
  (passenger ID, `src`, `dst`). The label is the output file name without extension.

## R8 – Command lines

- `analyze` prints a metrics table for one run, or the comparison table with `--compare`. With
  `--charts DIR` it saves the PNGs and prints their paths. Exit 0, or 2 on invalid input.
- `check-run` prints one line per rule (`PASS`, `FAIL (n)`, or `not checked`), up to 5 examples
  under each failure, the warnings, and a final `all checked rules pass` or `n rules failed`.
  Exit 0, 1 or 2 (FR-015).
