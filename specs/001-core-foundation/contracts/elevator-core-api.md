# Interface Contract: `elevator_core` (shared, MicroPython-compatible)

Public API that later features (simulator, algorithm, firmware, GUI) depend on. Everything here
must run unchanged on CPython ≥ 3.11 and MicroPython (research R6). Contract dicts are the shapes
in [`contracts/CONTRACT.md`](../../../contracts/CONTRACT.md).

---

## `elevator_core.rules`

```text
floors_from_contract(floors) -> set[int]
    floors: {"min": int, "max": int} | list[int]

class ElevatorSpec:
    ElevatorSpec.from_dict(elevator: dict) -> ElevatorSpec      # contract Elevator dict
    .id: str  .floors: set[int]  .initial_floor: int
    .max_persons: int  .max_weight_kg: float
    .door_open_s: float  .door_close_s: float
    .max_speed: float  .acceleration: float
    .boarding: dict  # {"mean", "std", "min"}
    .serves(floor: int) -> bool

class MotionModel:
    MotionModel(spec: ElevatorSpec)
    .travel_time(distance: float) -> float                     # seconds, distance >= 0
    .position_at(from_floor: int, to_floor: int, elapsed: float) -> float
    .speed_at(from_floor: int, to_floor: int, elapsed: float) -> float   # >= 0
    .braking_distance(speed: float) -> float                   # speed^2 / (2a)
    .can_stop_at(from_floor: int, to_floor: int, elapsed: float, floor: int) -> bool

UP = "up"; DOWN = "down"; IDLE = "idle"

class LookQueue:
    LookQueue(stops: list[int] = None, direction: str = IDLE)
    .insert_trip(src: int, dst: int, current_floor: float) -> None   # D1, direction-aware
    .next_stop() -> int | None
    .pop() -> int                     # removes the first stop, updates direction
    .as_list() -> list[int]           # copy; equals ElevatorState.queue
    .direction -> str                 # UP | DOWN | IDLE
    .direction_from(current_floor: float) -> str
```

**Guarantees**
- `travel_time(0) == 0`. Continuous at `distance == v²/a`.
- `position_at(f, t, 0) == f`, `position_at(f, t, travel_time(|t−f|)) == t`, clamped outside.
- `insert_trip` never duplicates a floor within a pass and always places `src` before `dst`.

---

## `elevator_core.protocol`

```text
CONFIG = "config"; REQUEST = "request"; STATE = "state"; RESPONSE = "response"; UNKNOWN = "unknown"

classify(msg: dict) -> str
    "building" in msg -> CONFIG
    "src" in msg      -> REQUEST
    "queue" in msg    -> STATE
    keys == {"request_id", "elevator_id"} -> RESPONSE
    else              -> UNKNOWN

encode(msg: dict) -> bytes            # one JSON object + b"\n"
decode(line: bytes) -> dict           # raises ValueError on malformed JSON / non-object

class LineBuffer:
    .feed(chunk: bytes) -> list[bytes]   # complete lines, no b"\n"/b"\r", empty lines dropped

class AlgorithmSession:
    AlgorithmSession(allocator: Allocator, on_error=None)
    .handle(msg: dict) -> dict | None    # Response dict only for REQUEST
    .handle_line(line: bytes) -> dict | None   # decode + handle; malformed -> on_error, None
    # an exception raised by the allocator is reported via on_error (no reply), never raised
```

---

## `elevator_core.allocation` (interface only in this feature)

```text
class Allocator:
    .on_config(config: dict) -> None
    .on_state(state: dict) -> None
    .on_request(request: dict) -> str     # chosen elevator_id
    # base implementation raises NotImplementedError
```
