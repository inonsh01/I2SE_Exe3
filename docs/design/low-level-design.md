# Low-Level Design – Smart Elevator Allocation System

Phase 3 deliverable (assignment item 4): the main classes, and for each, the main public methods and
parameters. Packages follow [`architecture.md`](architecture.md) and decision D14. Decision IDs refer
to [`decisions.md`](decisions.md). The allocation method itself is in
[`allocation-method.md`](allocation-method.md).

Notation: `method(param: type) → return`. "Contract dict" means a plain dict shaped exactly as the
contract defines (`Request`, `Response`, `ElevatorState`, `SimulationConfig`).

---

## 1. `elevator_core` (PC + ESP32, MicroPython-compatible)

Plain classes only: no `dataclasses`, no third-party libraries, no runtime `typing` (D11).

```mermaid
classDiagram
    direction LR
    class ElevatorSpec {
        +id: str
        +floors: set
        +initial_floor: int
        +max_persons: int
        +door_open_s: float
        +door_close_s: float
        +max_speed: float
        +acceleration: float
        +boarding: dict
        +from_dict(elevator) ElevatorSpec$
        +serves(floor) bool
    }
    class MotionModel {
        +travel_time(distance) float
        +position_at(from_floor, to_floor, elapsed) float
        +can_stop_at(from_floor, to_floor, elapsed, floor) bool
    }
    class LookQueue {
        +insert_trip(src, dst, current_floor)
        +next_stop() int
        +pop() int
        +as_list() list
        +direction_from(current_floor) str
    }
    class Allocator {
        <<interface>>
        +on_config(config)
        +on_state(state)
        +on_request(request) str
    }
    class SmartAllocator
    class LearnedDemand {
        +add(time_s, src)
        +shares(now) dict
    }
    class NearestAllocator
    class DirectionalNearestAllocator
    class ElevatorModel {
        +sync(state)
        +with_request(request) ElevatorModel
        +timeline(now) Timeline
        +commit(request)
    }
    class Timeline {
        +pickup_time(request_id) float
        +dropoff_time(request_id) float
        +is_full_at_pickup(request_id) bool
    }
    class CostFunction {
        +passenger_cost(request_time, pickup, dropoff) float
        +total(timeline, passengers) float
    }
    class StreamSession {
        +feed(chunk) bytes
    }
    class AlgorithmSession {
        +handle(msg) dict
    }
    MotionModel --> ElevatorSpec
    Allocator <|.. SmartAllocator
    Allocator <|.. NearestAllocator
    NearestAllocator <|-- DirectionalNearestAllocator
    SmartAllocator --> ElevatorModel
    SmartAllocator --> CostFunction
    SmartAllocator --> LearnedDemand
    ElevatorModel --> ElevatorSpec
    ElevatorModel --> MotionModel
    ElevatorModel --> LookQueue
    ElevatorModel ..> Timeline
    StreamSession --> AlgorithmSession
    AlgorithmSession --> Allocator
```

### 1.1 `rules`

**`ElevatorSpec`**: static data of one elevator, as in the contract's `Elevator`.

| Member | Description |
|---|---|
| `from_dict(elevator: dict) → ElevatorSpec` (static) | Build from a contract `Elevator` dict |
| `floors_from_contract(floors) → set` (function) | Expand a `Floors` range or array into a set |
| `serves(floor: int) → bool` | Whether the elevator stops at `floor` |
| fields | `id`, `floors`, `initial_floor`, `max_persons`, `max_weight_kg`, `door_open_s`, `door_close_s`, `max_speed`, `acceleration`, `boarding` (`mean`, `std`, `min`) |

**`MotionModel(spec: ElevatorSpec)`**: the motion model (D8).

| Method | Description |
|---|---|
| `travel_time(distance: float) → float` | Trip time in seconds: trapezoid if `distance ≥ v²/a`, else triangle |
| `position_at(from_floor: int, to_floor: int, elapsed: float) → float` | Fractional floor `elapsed` seconds after departure. Used by the simulator, the GUI (D15) and mid-trip checks. |
| `can_stop_at(from_floor: int, to_floor: int, elapsed: float, floor: int) → bool` | Whether the elevator can still brake for `floor` (D8) |

**`LookQueue(stops=None, direction="idle")`**: an elevator's stop queue under the LOOK rule (D1).

| Method | Description |
|---|---|
| `insert_trip(src: int, dst: int, current_floor: float)` | Insert pickup and dropoff floors in LOOK order, using the queue's own `direction` |
| `next_stop() → int or None` | The next stop |
| `pop() → int` | Remove the stop just reached |
| `as_list() → list[int]` | Exactly the contract's `ElevatorState.queue` |
| `direction_from(current_floor: float) → "up" / "down" / "idle"` | Toward the next stop (D9) |
| `serves(src: int, dst: int) → bool` | Whether the stops still pick up `src → dst` |
| `repair(trips: list, current_floor: float)` | Re-insert any waiting trip the stops no longer serve |

### 1.2 `allocation`

**`Allocator`** (interface): what every allocation algorithm implements.

| Method | Called |
|---|---|
| `on_config(config: dict)` | Once, at session start |
| `on_state(state: dict)` | On every `ElevatorState` |
| `on_request(request: dict) → str` | On every `Request`. Returns the chosen `elevator_id`. |

**`SmartAllocator(wait_scale=1200, tie_tolerance=0.01, use_priority=True, use_capacity=True,
prefer_restricted_s=0.0, learn_weight=0.0, exclude_full=False)`** implements `Allocator` with marginal cost (A1–A4).
`prefer_restricted_s` (D24), `learn_weight` (D26) and `exclude_full` (A3) are off by default. **`LearnedDemand(window_s=300)`**
keeps the recent source floors: `add(time_s, src)`, `shares(now) → {floor: share}`, and
`expected_wait_s(models, shares, now)` (function) predicts the next request's wait. **`NearestAllocator()`** implements the baseline (A5). **`DirectionalNearestAllocator()`**
the stronger one (A6). `ALGORITHMS` maps `"smart"`, `"nearest"` and `"nearest-direction"` to these
classes.

**`ElevatorModel(spec: ElevatorSpec, motion=None)`**: the algorithm's prediction of one elevator.

| Method | Description |
|---|---|
| `sync(state: dict)` | Correct floor, queue, time and on-board count from an `ElevatorState` |
| `with_request(request: dict) → ElevatorModel` | A **copy** with the request inserted by LOOK. The original is unchanged ("what if"). |
| `timeline(now: float, use_capacity=True) → Timeline` | The predicted timeline (allocation-method §2.2). With `use_capacity` off, passengers left behind are timed as if they got in. |
| `commit(request: dict)` | Add the request for real, after this elevator was chosen |

**`Timeline`**: an elevator's predicted timeline.

| Method | Description |
|---|---|
| `pickup_time(request_id: str) → float` | Predicted doors-open time at `src` |
| `dropoff_time(request_id: str) → float` | Predicted doors-open time at `dst` |
| `is_full_at_pickup(request_id: str) → bool` | Whether the elevator is predicted full when it first reaches them (A3) |
| `request_ids() → list[str]` | All passengers in this timeline |

**`CostFunction(wait_scale=1200, use_priority=True)`**

| Method | Description |
|---|---|
| `passenger_cost(request_time: float, pickup: float, dropoff: float) → float` | `(dropoff − request_time) + (pickup − request_time)² / wait_scale` (A2) |
| `total(timeline: Timeline, passengers: list) → float` | Sum over all passengers in the timeline |

### 1.3 `protocol`

| Member | Description |
|---|---|
| `classify(msg: dict) → "config" / "request" / "state" / "response" / "unknown"` | By shape: `building`, `src`, `queue`, or `request_id` + `elevator_id` only (D13) |
| `encode(msg: dict) → bytes` | One JSON line, newline-terminated |
| `decode(line: bytes) → dict` | Parse one line |
| `LineBuffer().feed(chunk: bytes) → list[bytes]` | Collect bytes from the socket and return complete lines (messages may arrive in pieces) |
| `AlgorithmSession(allocator, on_error=None)` | Dispatches messages to the allocator |
| `AlgorithmSession.handle(msg: dict) → dict or None` | Config → `on_config`. State → `on_state`. Request → `on_request`, returns a `Response` dict. Otherwise `None`. |
| `StreamSession(allocator, on_error=None)` | One connection: a `LineBuffer` and an `AlgorithmSession` |
| `StreamSession.feed(chunk: bytes) → bytes` | Handle every complete line, return the encoded replies |

`StreamSession` lives in the core, so both network wrappers (PC server, ESP32 firmware) only move
bytes. No message logic is written twice.

---

## 2. `simulator` (PC)

```mermaid
classDiagram
    direction LR
    class Simulation {
        +run() SimulationResult
    }
    class EventQueue {
        +schedule(event)
        +pop() Event
        +is_empty() bool
    }
    class Event {
        +time: float
    }
    class SimElevator {
        +assign(trip, now) list
        +handle(event) list
        +to_state(now) dict
    }
    class Trip {
        +request_id: str
        +src: int
        +dst: int
        +request_time: float
        +boarding_time: float
        +status: str
        +elevator_id: str
        +make_retry(now) Trip
    }
    class AlgorithmLink {
        <<interface>>
        +send_config(config)
        +send_state(state)
        +request(request) dict
    }
    class TcpAlgorithmLink
    class InProcessAlgorithmLink
    class OutputWriter
    class ErrorLog
    class SimulationResult
    Simulation --> EventQueue
    Simulation --> SimElevator
    Simulation --> Trip
    Simulation --> AlgorithmLink
    Simulation --> OutputWriter
    Simulation --> ErrorLog
    Simulation ..> SimulationResult
    EventQueue --> Event
    AlgorithmLink <|.. TcpAlgorithmLink
    AlgorithmLink <|.. InProcessAlgorithmLink
    SimElevator --> Trip
```

**`Simulation(config: dict, requests: list[dict], link: AlgorithmLink, output_path, errors_path)`**

| Method | Description |
|---|---|
| `run() → SimulationResult` | Send the config, seed the RNG from `seed`, schedule all request arrivals, then loop: pop the next event, handle it, schedule the events it returns, until the queue is empty or the abort rule fires (D10) |

Builds one elevator per entry in `building.elevators` (D19). `live` (§8) and `whatif` (§9) extend it
through `ELEVATOR` (the elevator class), `_open_output`, `_before_event`, `_on_request` and `_fail`.

**`EventQueue()`**: priority queue ordered by `(time, sequence)`, so same-time events run in the
order they were scheduled (D19).

| Method | Description |
|---|---|
| `schedule(event: Event)` | Add an event, ordered by its `time` |
| `pop() → Event` | Remove and return the earliest event |
| `is_empty() → bool` | |

**Events** (small classes, each with `time` and the fields it needs): `RequestArrival(trip)`,
`FloorPass(elevator_id, floor, token)`, `ElevatorArrive(elevator_id, token)`,
`DoorsOpen(elevator_id)`, `PassengerDone(elevator_id)`, `DoorsClosed(elevator_id)`.

**`SimElevator(spec: ElevatorSpec, rng, sink)`**: a simulated elevator, a state machine
(Idle → Moving → DoorsOpening → Transfer → DoorsClosing). `sink` is the `Simulation`, which receives
output rows, retries and state changes. Handlers **return** new events instead of scheduling them, so
each handler can be tested alone.

| Method | Description |
|---|---|
| `assign(trip: Trip, now: float) → list[Event]` | Insert by LOOK. If idle, start moving or open doors at once if already at `src` (D19). If moving, join the current trip only if it can still brake (D8). |
| `handle(event: Event) → list[Event]` | Pass the event to the matching handler below |
| `on_floor_pass(event)` | Update the last floor passed and report the state |
| `on_arrive(event)` | Stopped at a floor → `DoorsOpen` after `door_open_s` |
| `on_doors_open(event)` | Write `DROPOFF` / `PICKUP` (D6), start exits then boardings (D7). Trips that do not fit get a retry (D4). |
| `on_passenger_done(event)` | Next exiting or boarding passenger, or start closing the doors |
| `on_doors_closed(event)` | Depart: schedule `FloorPass` events and `ElevatorArrive` at the next stop, or become idle |
| `to_state(now: float) → dict` | Contract `ElevatorState`: `floor`, `queue`, `persons`, `load_kg = persons × max_weight_kg / max_persons` (D5) |

`draw_boarding_time(rng, boarding: dict) → float` (function): `max(min, gauss(mean, std))` (D2).

**`Trip`**: one request while it is handled (D19).

| Member | Description |
|---|---|
| fields | `request_id`, `original_id`, `attempt`, `src`, `dst`, `direction`, `request_time`, `boarding_time` (drawn on boarding, reused on exit, D2), `status` (`waiting` / `on_board` / `done` / `retried` / `failed`), `elevator_id` |
| `from_request(request: dict) → Trip` (static) | |
| `as_request() → dict` | The contract `Request` for this attempt |
| `make_retry(now: float) → Trip` | Next attempt: `R5` → `R5-2` → `R5-3` (D4) |

**`AlgorithmLink`** (interface)

| Method | Description |
|---|---|
| `send_config(config: dict)` | Once at start |
| `send_state(state: dict)` | No reply expected |
| `request(request: dict) → dict or None` | Send and wait. `None` on timeout (5 s) or no response (D10). Records the latency. |
| `close()` | |

- **`TcpAlgorithmLink(host: str, port: int, timeout_s=5.0)`**: the real link (D13).
- **`InProcessAlgorithmLink(allocator: Allocator)`**: no network, for tests and the `whatif`
  experiments. Normal runs always use TCP (P2).

**`OutputWriter(path)`**: `write(event, trip, time, floor)`, `close()`. Writes `output.csv` rows via
`contract_io`, with 3 decimals (D18).

**`ErrorLog(path)`**: `record(request_id, time, reason)`, `success()`. Counts consecutive and total
failures. `Simulation` uses the counts for the abort rule (10 in a row, or more than 50% after 20
requests, D10).

**`SimulationResult`**: request count, retries, failed count, latencies (ms), run time, and why the
run was aborted, if it was. `summary_lines()` formats them.

**CLI:** `simulate --config <path> --requests <path> --algo <host:port> [--out output.csv]
[--errors errors.log]`

---

## 3. `generator` (PC)

```mermaid
classDiagram
    direction LR
    class RequestGenerator {
        +generate() list
    }
    class TrafficPattern {
        +name: str
        +shares: list
        +pick_trip(u_kind, u_pair, trips) tuple
    }
    class TripTable {
        +pairs(kind) list
    }
    RequestGenerator --> TrafficPattern
    RequestGenerator --> TripTable
    TrafficPattern ..> TripTable
```

**`RequestGenerator(config: dict, pattern=None, duration_s=3600, rate_per_min=None)`**

| Method | Description |
|---|---|
| `generate() → list[dict]` | Poisson arrivals at `rate_per_min` (default from `occupants` and the pattern) over `duration_s`. RNG seeded from `config.seed`. Sorted by `time_s`, with strictly increasing times (D3). |

**`TrafficPattern(name: str, shares: list)`**: one class for every traffic pattern. A pattern is data:
a list of `(trip kind, share)`. `PATTERNS` holds the four instances `up_peak`, `down_peak`, `lunch`
and `interfloor` with the trip mixes in D3, and `pattern_for(building_type)` gives the default.
`pick_trip(u_kind, u_pair, trips) → (src, dst)` picks a trip from two uniform numbers.

**`TripTable(config: dict)`**: every `(src, dst)` pair served by some elevator, split by kind
(`from_lobby`, `to_lobby`, `between`, `any`). `lobby_floor(config)` finds the lobby.

**CLI:** `generate --config <path> [--duration 3600] [--pattern up_peak|down_peak|lunch|interfloor]
[--rate <per-min>] [--out requests.csv]`

---

## 4. `contract_io` (PC)

| Member | Description |
|---|---|
| `load_config(path) → dict` | Read, validate against the schema (`jsonschema`), and check contract §13 rules 1–5 and 7. Raises `ContractError` with a clear message. |
| `read_requests(path, config) → list[dict]` | Read and validate `requests.csv` (header, sorting, rule 6) |
| `write_requests(path, requests)` | Write `requests.csv` with 3 decimals (D18) |
| `OutputCsvWriter(path)` | `write_row(request_id, time_s, src, dst, elevator_id, event, floor)` |
| `read_output(path) → list[dict]` | Read `output.csv` |
| `validate_response(response, request, config)` | Rule 8. Raises `ContractError` if the elevator is unknown or does not serve `src` and `dst`. |
| `ContractError(Exception)` | Validation failure with a human-readable message |

---

## 5. `algo_server` (PC) and `firmware/esp32` (MicroPython)

**`TcpAlgorithmServer(allocator_factory, host="0.0.0.0", port=5000, log=None)`**

| Method | Description |
|---|---|
| `bind()` | Open the listening socket |
| `serve_forever()` | Accept one simulator connection at a time. For each connection, create a new allocator and `StreamSession`, and send back its replies. |
| `stop()`, `close()` | End the loop, close the socket |

**CLI:** `algo-server [--host 0.0.0.0] [--port 5000] [--algo smart|nearest|nearest-direction] [--no-priority]
[--no-capacity] [--learn <weight>]`

**`firmware/esp32`** (D12, D23, D25):
- `settings.py`: network name, password, port, algorithm, LED pin and type (plain or color), memory
  collection and report intervals.
- `server.py`: `open_listener(port)`, `serve_connection(conn, allocator, log)`,
  `serve_forever(listener, allocator_factory, log, led=None)`. Platform-neutral: the same shared
  `StreamSession` as the PC server, with MicroPython sockets.
- `board.py`: `start_access_point(ssid, password)` (address `192.168.4.1`) and
  `Led(pin, rgb=False, swap_rg=False, wifi=None)`, which shows the board's state (D25).
- `main.py`: runs on power-up and starts the access point, the LED and the server.
- `local.py`: runs the same server on the PC, for tests.

---

## 6. `analysis` (PC)

| Member | Description |
|---|---|
| `RunData.load(config_path, output_path, errors_path=None) → RunData` | Load a run and link retries (`R5` + `R5-2` + …) into one `Journey` per passenger (D4) |
| `Metrics.compute(run: RunData) → Metrics` | Passenger, delivered, full-arrival and failed counts, and `Stat`s (average, 95th percentile, maximum) of total, waiting and travel time (D21) |
| `compare(runs: dict[str, RunData]) → list` | Side-by-side metrics, e.g. smart vs baseline |
| `format_metrics(metrics, name)`, `format_comparison(runs)` | Text tables |
| `wait_histogram(run, path)`, `compare_bars(runs, path)` | matplotlib charts saved as PNG (D16) |
| `check_run(config, requests, output_path, errors_path=None) → CheckReport` | Check a run's files against the invariants (D21) |

**CLI:** `analyze --config <path> --output <path> [--errors <path>] [--compare <output2>]
[--compare-errors <path>] [--charts <folder>]`

**CLI:** `check-run --config <path> --requests <path> --output <path> [--errors <path>]`

---

## 7. `gui` (PC)

```mermaid
classDiagram
    direction LR
    class EventSource {
        <<interface>>
        +config() dict
        +rows() list
    }
    class FileEventSource
    class ReplayTimeline {
        +duration: float
        +elevator_position(elevator_id, t) float
        +door_state(elevator_id, t) tuple
        +waiting_at(floor, t) int
        +onboard(elevator_id, t) int
    }
    class ReplayController {
        +tick(real_dt) float
        +toggle()
        +faster()
        +slower()
        +seek(t)
    }
    class BuildingView {
        +draw(surface, area, t)
    }
    EventSource <|.. FileEventSource
    ReplayTimeline ..> EventSource : built from its data
    BuildingView ..> ReplayTimeline
```

| Member | Description |
|---|---|
| `EventSource` / `FileEventSource(config_path, output_path)` | Supplies a finished run's `config()` and output `rows()` |
| `ReplayTimeline(config, rows)` | Rebuilds each elevator's movement between stops from the motion model (D15, D22) and answers queries at any time `t`, including `delivered_by(t)` and `average_wait_by(t)` |
| `ReplayController(duration, speed=10)` | `play`, `pause`, `toggle`, `faster`, `slower`, `seek`, `jump`, `restart`. `tick(real_dt)` returns the current replay time. |
| `BuildingView(name, timeline, color)` | pygame drawing of shafts, cars, waiting passengers, and a metrics panel |
| `render_frame(runs, t, size, speed=10, playing=False, surface=None)` | One frame. With two runs it draws two `BuildingView`s side by side. |

**CLI:** `replay --config <path> --output <path> [--compare <output2>] [--speed 10]
[--screenshot <png>] [--at <t>]`

---

## 8. `live` (PC): the live view (D25)

A run of the simulator that is drawn while it happens. It is `simulate` paced by a clock, so the
files it writes are the same.

```mermaid
classDiagram
    direction LR
    class Simulation
    class SimElevator
    class LiveSimulation {
        +run() SimulationResult
    }
    class LiveElevator
    class LiveClock {
        +now() float
        +wait_until(sim_time) bool
        +hold_at(sim_time)
        +release()
        +toggle()
        +set_speed(speed)
    }
    class LiveFeed {
        +snapshot(elevator, time)
        +row(event, trip, time, floor)
        +decision(decision)
        +latest(elevator_id, t) Snapshot
    }
    class LiveTimeline {
        +elevator_position(elevator_id, t) float
        +door_state(elevator_id, t) tuple
        +waiting_at(floor, t) int
        +onboard(elevator_id, t) int
    }
    class BuildingView
    Simulation <|-- LiveSimulation
    SimElevator <|-- LiveElevator
    LiveSimulation --> LiveElevator
    LiveSimulation --> LiveClock
    LiveSimulation --> LiveFeed
    LiveTimeline --> LiveFeed
    BuildingView ..> LiveTimeline
```

| Member | Description |
|---|---|
| `LiveSimulation(config, requests, link, output_path, errors_path, clock, feed)` | A `Simulation` that waits for the clock before each event and reports to the feed |
| `LiveElevator` | A `SimElevator` that reports a `Snapshot` after every event and assignment |
| `LiveClock(speed)` | Simulated time = wall time × speed. Held while paused or while the algorithm decides. |
| `LiveFeed(config, requests)` | What the run reports: `Snapshot`s, output rows and `Decision`s (chosen elevator or failure reason, and response time) |
| `LiveTimeline(feed)` | Answers the same queries as `ReplayTimeline`, so `BuildingView` draws both |
| `render_live_frame(timeline, feed, t, size, speed, address, paused, surface=None)` | One frame: the building, the decisions panel and the status bar |

The simulation runs in a worker thread and the window draws in the main thread.

**CLI:** `live --config <path> --requests <path> --algo <host:port> [--speed 10] [--out output.csv]
[--errors errors.log] [--screenshot <png>] [--at <t>]`

---

## 9. `whatif` (PC): experiments beyond the contract (D24)

Reassigning a waiting passenger and parking empty elevators need messages the contract does not have.
This package runs in-process only, is used by `scripts/experiments.py`, and is never part of a normal
run.

| Member | Description |
|---|---|
| `WhatIfSimulation(config, requests, allocator, output_path, errors_path, park=False, reassign=False)` | A `Simulation` with parking and reassignment |
| `WhatIfElevator` | A `SimElevator` that can `park_to(floor, now)` and `unassign(trip, now)` |
| `ReassigningSmart` | A `SmartAllocator` with `reconsider(request_id, now, margin_s)`: move a waiting passenger if that saves more than `margin_s` |
| `without_trip(queue, src, dst, others, on_board_dsts) → LookQueue` | A queue without one trip's stops, where no other passenger needs them |
