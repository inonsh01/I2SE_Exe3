# Data Model: Analysis and Run Checker

| Entity | Fields | Notes |
|---|---|---|
| `Attempt` | `request_id`, `number` (1, 2, …), `events` (event → row), `failed` (bool) | `failed` = listed in `errors.log` |
| `Journey` | `passenger_id`, `src`, `dst`, `attempts` (ordered) | `assign_time` = first attempt's `ASSIGN`; `pickup_time` and `dropoff_time` from the last attempt; `delivered` = last attempt has `DROPOFF` |
| `RunData` | `config`, `rows`, `errors` (list of `(request_id, time_s, reason)` or `None` if no log), `journeys` (ordered by first `ASSIGN`, then ID) | `RunData.load(config_path, output_path, errors_path=None)` |
| `Stat` | `avg`, `p95`, `max` | nearest-rank p95 (research R2) |
| `Metrics` | `passengers`, `delivered`, `undelivered`, `full_arrivals`, `failed` (`None` without a log), `total`, `waiting`, `travel` (`Stat` or `None`) | `Metrics.compute(run)` |
| `RuleResult` | `number`, `name`, `status` (`pass` / `fail` / `not checked`), `violations` (list of strings) | `examples` = first 5 violations |
| `CheckReport` | `results` (9 `RuleResult`), `warnings` | `ok` = no rule failed |

Rules:

- `Journey.total = dropoff_time − assign_time`, `waiting = pickup_time − assign_time`,
  `travel = dropoff_time − pickup_time` (D21), defined only when `delivered`.
- `full_arrivals` = the number of attempts with `number ≥ 2`.
