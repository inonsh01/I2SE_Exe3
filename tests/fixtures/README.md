# Test fixtures

Broken copies of `contracts/example.config.json` and small requests files. Each breaks exactly one
rule. Used by `tests/unit/contract_io/`.

## configs/

| File | What is broken | Rule |
|---|---|---|
| `unknown_key.json` | extra key `speed` in `elevators[0]` | schema (`additionalProperties`) |
| `missing_key.json` | `max_persons` removed from `E2` | schema (`required`) |
| `duplicate_id.json` | `E2` renamed to `E1` | §13 rule 1 |
| `elevator_floor_outside.json` | `E2` serves floor 25 (building is −2..20) | §13 rule 2 |
| `initial_floor_not_served.json` | `E2` `initial_floor` 5, not in its floors | §13 rule 3 |
| `range_max_lt_min.json` | building floors `{min: 2, max: -3}` | §13 rule 4 |
| `boarding_min_gt_mean.json` | `E1` `boarding_time_s.min` 2.0 > mean 1.2 | §13 rule 5 |
| `lobby_outside.json` | `lobby_floor` 30 | §13 rule 7 |

## requests/ (read against the example config)

| File | Content | Expected |
|---|---|---|
| `valid.csv` | 4 rows, including equal times and basements | accepted |
| `header_only.csv` | header only | accepted, no requests |
| `crlf.csv` | Windows line endings | accepted |
| `unsorted.csv` | row 3 earlier than row 2 | rejected, names row 3 / `R2` |
| `equal_time_wrong_order.csv` | equal times, `R2` before `R1` | rejected |
| `src_equals_dst.csv` | `src = dst = 4` | rejected (rule 6) |
| `no_elevator_serves.csv` | floor 25 served by no elevator | rejected (rule 6) |
| `bad_header.csv` | `time` instead of `time_s` | rejected |
| `duplicate_id.csv` | `R1` twice | rejected |
| `bad_type.csv` | `src` = `abc` | rejected |
