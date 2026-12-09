# Data Model: Simulator (005)

Inputs and outputs are contract data. The classes below are internal (D19).

## Trip (`simulator.trip`)

| Field | Type | Notes |
|---|---|---|
| `request_id` | str | `R5`, or `R5-2` for a retry (D4) |
| `original_id` | str | `R5` for every attempt |
| `attempt` | int | 1, 2, … |
| `src`, `dst` | int | contract floors |
| `request_time` | float | this attempt's request time |
| `direction` | `up` / `down` | from `src` and `dst` |
| `boarding_time` | float or None | drawn when boarding starts, reused for the exit (D2) |
| `status` | `waiting` / `on_board` / `done` / `retried` / `failed` | |
| `elevator_id` | str or None | after `ASSIGN` |

- **Methods:** `from_request(dict)`, `as_request() -> dict` (contract `Request`), and
  `make_retry(now) -> Trip` (`attempt + 1`, ID `original-attempt`, request time `now`).

## Events (`simulator.events`)

| Event | Fields | Handled by |
|---|---|---|
| `RequestArrival` | `time`, `trip` | `Simulation` |
| `FloorPass` | `time`, `elevator_id`, `floor`, `token` | `SimElevator.on_floor_pass` |
| `ElevatorArrive` | `time`, `elevator_id`, `token` | `SimElevator.on_arrive` |
| `DoorsOpen` | `time`, `elevator_id` | `SimElevator.on_doors_open` |
| `PassengerDone` | `time`, `elevator_id` | `SimElevator.on_passenger_done` |
| `DoorsClosed` | `time`, `elevator_id` | `SimElevator.on_doors_closed` |

`EventQueue`: `schedule(event)`, `pop()`, `is_empty()`, ordered by `(time, sequence)`.

## SimElevator (`simulator.elevator`)

| Field | Type | Notes |
|---|---|---|
| `spec` | `ElevatorSpec` | from the config |
| `motion` | `MotionModel` | D8 |
| `floor` | int | the current floor, or the last floor passed while moving |
| `phase` | `idle` / `moving` / `opening` / `transfer` / `closing` | research R3 |
| `queue` | `LookQueue` | exactly the reported `ElevatorState.queue` (D20 timing) |
| `on_board` | list of Trip | never more than `spec.max_persons` |
| `waiting` | list of Trip | assigned, not yet boarded |
| `trip_from`, `trip_start`, `target`, `token` | int, float, int, int | the trip in progress (R4) |
| `actions` | list | the remaining exits/boardings at this stop |
| `blocked` | list of Trip | could not board at this stop; retried when the doors start closing |

- **Handlers:** `assign(trip, now)`, `on_floor_pass`, `on_arrive`, `on_doors_open`,
  `on_passenger_done` and `on_doors_closed` each return new events. `to_state(now)` returns the
  contract `ElevatorState`.

## Records (`simulator.records`)

- **`OutputWriter(path)`:** `assign(trip, time)`, `pickup(trip, time)`, `dropoff(trip, time)`, and
  `close()`. Rows are written with `contract_io.OutputCsvWriter`.
- **`ErrorLog(path)`:** `success()`, `record(request_id, time, reason)`, `total`, `in_a_row`, and
  `close()`.

## SimulationResult (`simulator.simulation`)

| Field | Notes |
|---|---|
| `requests` | requests sent to the algorithm, retries included |
| `retries` | full arrivals (D4) |
| `failed` | timeouts and invalid replies (D10) |
| `latencies_ms` | one per answered request |
| `aborted` | `None` or the reason |
| `wall_s` | real seconds the run took |
