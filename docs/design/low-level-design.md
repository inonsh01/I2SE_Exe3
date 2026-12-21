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
        +from_dict(d) ElevatorSpec$
        +serves(floor) bool
    }
    class MotionModel {
        +travel_time(distance) float
        +position_at(from_floor, to_floor, elapsed) float
        +can_stop_at(from_floor, to_floor, elapsed, floor) bool
    }
    class LookQueue {
        +insert_trip(src, dst, current_floor, direction)
        +next_stop() int
        +pop() int
        +as_list() list
        +direction(current_floor) str
    }
    class Allocator {
        <<interface>>
        +on_config(config)
        +on_state(state)
        +on_request(request) str
    }
    class SmartAllocator
    class NearestAllocator
    class ElevatorModel {
        +sync(state)
        +with_request(request) ElevatorModel
        +timeline() Timeline
        +commit(request)
    }
    class Timeline {
        +pickup_time(request_id) float
        +dropoff_time(request_id) float
        +is_full_at_pickup(request_id) bool
    }
    class CostFunction {
        +passenger_cost(request_time, pickup, dropoff) float
    }
    class AlgorithmSession {
        +handle(msg) dict
    }
    MotionModel --> ElevatorSpec
    Allocator <|.. SmartAllocator
    Allocator <|.. NearestAllocator
    SmartAllocator --> ElevatorModel
    SmartAllocator --> CostFunction
    ElevatorModel --> ElevatorSpec
    ElevatorModel --> MotionModel
    ElevatorModel --> LookQueue
    ElevatorModel ..> Timeline
    AlgorithmSession --> Allocator
```

### 1.1 `rules`

**`ElevatorSpec`**: static data of one elevator, as in the contract's `Elevator`.

| Member | Description |
|---|---|
| `from_dict(d: dict) → ElevatorSpec` (static) | Build from a contract `Elevator` dict. Expands a `Floors` range or array into a set. |
| `serves(floor: int) → bool` | Whether the elevator stops at `floor` |
| fields | `id`, `floors`, `initial_floor`, `max_persons`, `max_weight_kg`, `door_open_s`, `door_close_s`, `max_speed`, `acceleration`, `boarding` (`mean`, `std`, `min`) |

**`MotionModel(spec: ElevatorSpec)`**: the motion model (D8).

| Method | Description |
|---|---|
| `travel_time(distance: float) → float` | Trip time in seconds: trapezoid if `distance ≥ v²/a`, else triangle |
| `position_at(from_floor: int, to_floor: int, elapsed: float) → float` | Fractional floor `elapsed` seconds after departure. Used by the simulator (floor-pass events), the GUI (D15) and mid-trip checks. |
| `can_stop_at(from_floor: int, to_floor: int, elapsed: float, floor: int) → bool` | Whether the elevator can still brake for `floor` (D8) |

**`LookQueue()`**: an elevator's stop queue under the LOOK rule (D1).

| Method | Description |
|---|---|
| `insert_trip(src: int, dst: int, current_floor: float, direction: str)` | Insert pickup and dropoff floors in LOOK order (no duplicates) |
| `next_stop() → int or None` | The next stop |
| `pop() → int` | Remove the stop just reached |
| `as_list() → list[int]` | Exactly the contract's `ElevatorState.queue` |
| `direction(current_floor: float) → "up" / "down" / "idle"` | Inferred from the next stop (D9) |

**`draw_boarding_time(rng, boarding: dict) → float`** (function): `max(min, gauss(mean, std))`
(D2). Used by the simulator only.

### 1.2 `allocation`

**`Allocator`** (interface): what every allocation algorithm implements.

| Method | Called |
|---|---|
| `on_config(config: dict)` | Once, at session start |
| `on_state(state: dict)` | On every `ElevatorState` |
| `on_request(request: dict) → str` | On every `Request`. Returns the chosen `elevator_id`. |

**`SmartAllocator(wait_scale=120, tie_tolerance=0.01, use_priority=True, use_capacity=True)`**
implements `Allocator` with marginal cost (A1–A4). **`NearestAllocator()`** implements the baseline
(A5).

**`ElevatorModel(spec: ElevatorSpec)`**: the algorithm's prediction of one elevator.

| Method | Description |
|---|---|
| `sync(state: dict)` | Correct floor, queue, time and on-board count from an `ElevatorState` |
| `with_request(request: dict) → ElevatorModel` | A **copy** with the request inserted by LOOK. The original is unchanged ("what if"). |
| `timeline() → Timeline` | The predicted timeline (allocation-method §2.2) |
| `commit(request: dict)` | Add the request for real, after this elevator was chosen |

**`Timeline`**: an elevator's predicted timeline.

| Method | Description |
|---|---|
| `pickup_time(request_id: str) → float` | Predicted doors-open time at `src` |
| `dropoff_time(request_id: str) → float` | Predicted doors-open time at `dst` |
| `is_full_at_pickup(request_id: str) → bool` | For A3 |
| `request_ids() → list[str]` | All passengers in this timeline |

**`CostFunction(wait_scale=120, use_priority=True)`**

| Method | Description |
|---|---|
| `passenger_cost(request_time: float, pickup: float, dropoff: float) → float` | `(dropoff − request_time) + (pickup − request_time)² / wait_scale` (A2) |
| `total(timeline: Timeline, requests: dict) → float` | Sum over all passengers in the timeline |

### 1.3 `protocol`

| Member | Description |
|---|---|
| `classify(msg: dict) → "config" / "request" / "state" / "response"` | By shape: `building`, `src`, `queue`, or `request_id` + `elevator_id` only (D13) |
| `encode(msg: dict) → bytes` | One JSON line, newline-terminated |
| `decode(line: bytes) → dict` | Parse one line |
| `LineBuffer.feed(data: bytes) → list[bytes]` | Collect bytes from the socket and return complete lines (messages may arrive in pieces) |
| `AlgorithmSession(allocator: Allocator)` | Dispatches messages to the allocator |
| `AlgorithmSession.handle(msg: dict) → dict or None` | Config → `on_config`. State → `on_state`. Request → `on_request`, returns a `Response` dict. Otherwise `None`. |

`AlgorithmSession` lives in the core, so both network wrappers (PC server, ESP32 firmware) only move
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
        +schedule(time, event)
        +pop() Event
        +is_empty() bool
    }
    class Event {
        <<abstract>>
        +time: float
    }
    class SimElevator {
        +assign(trip, now) list
        +on_arrive(now) list
        +on_doors_open(now) list
        +on_passenger_done(now) list
        +on_doors_closed(now) list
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
        +request(req) dict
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

**`Simulation(config: dict, requests: list[dict], algo_link: AlgorithmLink, output_path, errors_path)`**

| Method | Description |
|---|---|
| `run() → SimulationResult` | Send the config, seed the RNG from `seed`, schedule all request arrivals, then loop: pop the next event, handle it, schedule the events it returns, until the queue is empty or the abort rule fires (D10) |

Builds one `SimElevator` per entry in `building.elevators` (D19).

**`EventQueue()`**: priority queue ordered by `(time, sequence)`, so same-time events run in the
order they were scheduled (D19).

| Method | Description |
|---|---|
| `schedule(time: float, event: Event)` | Add an event |
| `pop() → Event` | Remove and return the earliest event |
| `is_empty() → bool` | |

**Events** (small classes, each with `time` and the fields it needs): `RequestArrival(trip)`,
`FloorPass(elevator_id, floor)`, `ElevatorArrive(elevator_id, floor)`, `DoorsOpen(elevator_id)`,
`PassengerDone(elevator_id)`, `DoorsClosed(elevator_id)`.

**`SimElevator(spec: ElevatorSpec, rng)`**: a simulated elevator, a state machine
(Idle → Moving → DoorsOpening → Transfer → DoorsClosing). Handlers **return** new events instead of
scheduling them, so each handler can be tested alone.

| Method | Description |
|---|---|
| `assign(trip: Trip, now: float) → list[Event]` | Insert by LOOK. If idle, start moving or open doors at once if already at `src` (D19). If moving, join the current trip only if it can still brake (D8). |
| `on_arrive(now) → list[Event]` | Stopped at a floor → `DoorsOpen` after `door_open_s` |
| `on_doors_open(now) → list[Event]` | Write `DROPOFF` / `PICKUP` (D6), start exits then boardings (D7). Trips that do not fit get a retry (D4). |
| `on_passenger_done(now) → list[Event]` | Next exiting or boarding passenger, or start closing the doors |
| `on_doors_closed(now) → list[Event]` | Depart: schedule `FloorPass` events and `ElevatorArrive` at the next stop, or become idle |
| `to_state(now) → dict` | Contract `ElevatorState`: `floor`, `queue`, `persons`, `load_kg = persons × max_weight_kg / max_persons` (D5) |

**`Trip`**: one request while it is handled (D19).

| Member | Description |
|---|---|
| fields | `request_id`, `original_id`, `attempt`, `src`, `dst`, `request_time`, `boarding_time` (drawn on boarding, reused on exit, D2), `status` (`waiting` / `on_board` / `done` / `failed`), `elevator_id` |
| `from_request(req: dict) → Trip` (static) | |
| `make_retry(now: float) → Trip` | Next attempt: `R5` → `R5-2` → `R5-3` (D4) |

**`AlgorithmLink`** (interface)

| Method | Description |
|---|---|
| `send_config(config: dict)` | Once at start |
| `send_state(state: dict)` | No reply expected |
| `request(req: dict) → dict or None` | Send and wait. `None` on timeout (5 s) or invalid response (D10). Records the latency. |
| `close()` | |

- **`TcpAlgorithmLink(host: str, port: int, timeout_s=5.0)`**: the real link (D13).
- **`InProcessAlgorithmLink(allocator: Allocator)`**: for tests only, no network. Normal runs always
  use TCP (P2).

**`OutputWriter(path)`**: `assign(trip, time)`, `pickup(trip, time, floor)`, `dropoff(trip, time,
floor)`. Writes `output.csv` rows via `contract_io`, with 3 decimals (D18).

**`ErrorLog(path)`**: `record(request_id, time, reason)`. Tracks consecutive and total failures for
the abort rule (10 in a row, or more than 50% after 20 requests, D10).

**`SimulationResult`**: request count, failed count, full arrivals, latency stats (min / avg / max
ms), and whether the run was aborted.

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
        <<interface>>
        +pick_trip(rng, floors, lobby) tuple
    }
    class UpPeak
    class DownPeak
    class Lunch
    class Interfloor
    RequestGenerator --> TrafficPattern
    TrafficPattern <|.. UpPeak
    TrafficPattern <|.. DownPeak
    TrafficPattern <|.. Lunch
    TrafficPattern <|.. Interfloor
```

**`RequestGenerator(config: dict, pattern: TrafficPattern, duration_s=3600, rate_per_min=None)`**

| Method | Description |
|---|---|
| `generate() → list[dict]` | Poisson arrivals at `rate_per_min` (default derived from `occupants` and the pattern) over `duration_s`. RNG seeded from `config.seed`. Only `(src, dst)` pairs served by some elevator. Sorted by `time_s`, then `request_id` (D3). |

**`TrafficPattern`** (interface): `pick_trip(rng, floors: list[int], lobby: int) → (src, dst)`.
Implementations `UpPeak`, `DownPeak`, `Lunch`, `Interfloor` with the trip mixes in D3.
`pattern_for(building_type) → TrafficPattern` gives the default.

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

**`TcpAlgorithmServer(allocator_factory, host="0.0.0.0", port=5000)`**

| Method | Description |
|---|---|
| `serve_forever()` | Accept one simulator connection at a time. For each connection, create a new allocator and `AlgorithmSession`, feed bytes through `LineBuffer`, and send back any `Response`. |

**CLI:** `algo-server [--port 5000] [--algo smart|nearest] [--no-priority] [--no-capacity]`

**`firmware/esp32`** (D12, D23):
- `settings.py`: network name, password, port, algorithm, LED pin and type (plain or color), memory report interval.
- `server.py`: `open_listener(port)`, `serve_connection(conn, allocator, log)`,
  `serve_forever(listener, allocator_factory, log, led)`. Platform-neutral: the same shared
  `StreamSession` as the PC server, with MicroPython sockets.
- `board.py`: `start_access_point(ssid, password)` (address `192.168.4.1`) and `Led(pin)`, which
  blinks while waiting and stays on while a simulator is connected.
- `main.py`: runs on power-up and starts the access point, the LED and the server.
- `local.py`: runs the same server on the PC, for tests.

---

## 6. `analysis` (PC)

| Member | Description |
|---|---|
| `RunData.load(config_path, output_path, errors_path=None) → RunData` | Load a run and link retries (`R5` + `R5-2` + …) into one passenger journey (D4) |
| `Metrics.compute(run: RunData) → Metrics` | Average and max of total, waiting and travel time, full arrivals, failed requests |
| `compare(runs: dict[str, RunData]) → table` | Side-by-side metrics, e.g. smart vs baseline |
| `Charts.wait_histogram(run, path)`, `Charts.compare_bars(runs, path)` | matplotlib charts saved as images (D16) |

**CLI:** `analyze --config <path> --output <path> [--errors <path>] [--compare <output2>]`

---

## 7. `gui` (PC)

```mermaid
classDiagram
    direction LR
    class EventSource {
        <<interface>>
        +events() list
    }
    class FileEventSource
    class LiveEventSource {
        future
    }
    class ReplayTimeline {
        +elevator_position(elevator_id, t) float
        +waiting_at(floor, t) int
        +onboard(elevator_id, t) int
        +duration() float
    }
    class ReplayController {
        +play()
        +pause()
        +set_speed(x)
        +seek(t)
        +tick(real_dt) float
    }
    class BuildingView {
        +draw(surface, timeline, t)
    }
    class CompareView {
        +draw(surface, t)
    }
    EventSource <|.. FileEventSource
    EventSource <|.. LiveEventSource
    ReplayTimeline --> EventSource
    CompareView --> BuildingView
    BuildingView ..> ReplayTimeline
```

| Class | Description |
|---|---|
| `EventSource` / `FileEventSource(config_path, output_path)` | Supplies events. `LiveEventSource` is future work (D15). |
| `ReplayTimeline(config, source)` | Rebuilds each elevator's movement between stops from the motion model (D15) and answers position queries at any time `t` |
| `ReplayController` | Play / pause / speed / seek. `tick(real_dt)` returns the current simulation time. |
| `BuildingView` | pygame drawing of shafts, cars, waiting passengers, and a metrics panel |
| `CompareView` | Two `BuildingView`s side by side for two runs |

**CLI:** `replay --config <path> --output <path> [--compare <output2>]`
