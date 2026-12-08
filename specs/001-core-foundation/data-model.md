# Data Model: Core Foundation (001)

Entities from [spec.md](spec.md) "Key Entities". Contract shapes are defined by
[`contracts/CONTRACT.md`](../../contracts/CONTRACT.md) and are passed between modules as plain dicts
exactly in that shape. The classes below hold derived data only.

---

## Contract dicts (unchanged shapes)

| Name | Shape (contract section) | Used by |
|---|---|---|
| `SimulationConfig` | `{seed, building}` (§4) | `contract_io.load_config` → everyone |
| `Building` | `{name, address?, floors, metadata?, elevators}` (§5) | |
| `Elevator` | `{id, floors, initial_floor, max_weight_kg, max_persons, door_open_s, door_close_s, max_speed_floors_per_s, acceleration_floors_per_s2, boarding_time_s}` (§7) | `ElevatorSpec.from_dict` |
| `Request` | `{request_id, time_s, src, dst}` (§9) | requests file rows, protocol |
| `Response` | `{request_id, elevator_id}` (§10) | protocol, `validate_response` |
| `ElevatorState` | `{elevator_id, time_s, floor, queue, persons?, load_kg?}` (§8) | protocol |
| Output row | `{request_id, time_s, src, dst, elevator_id, event, floor}` (§12) | output file |

---

## FloorSet (helper, `elevator_core.rules`)

- **Represents:** a contract `Floors` value.
- **Built from:** `{"min": a, "max": b}` → all integers `a..b` inclusive; or `[f1, f2, …]` → those
  floors.
- **Validation:** done in `contract_io` (schema + rule 4). The core assumes valid input.
- **Exposed as:** a Python `set` of ints, plus a sorted list when order is needed.

## ElevatorSpec (`elevator_core.rules`)

| Field | Source | Notes |
|---|---|---|
| `id` | `Elevator.id` | |
| `floors` | `Elevator.floors` → set | |
| `initial_floor` | `Elevator.initial_floor` | must be in `floors` (rule 3) |
| `max_persons` | `Elevator.max_persons` | |
| `max_weight_kg` | `Elevator.max_weight_kg` | used for `load_kg` estimate (D5) |
| `door_open_s`, `door_close_s` | same names | |
| `max_speed` | `max_speed_floors_per_s` | `v` |
| `acceleration` | `acceleration_floors_per_s2` | `a` |
| `boarding` | `boarding_time_s` | dict `{mean, std, min}` |

- **Behavior:** `serves(floor) → bool`.
- **Immutable** after construction.

## MotionModel (`elevator_core.rules`)

- **Holds:** `v`, `a` from one `ElevatorSpec`.
- **Derived constant:** `full_speed_distance = v²/a` (distance needed to reach top speed and stop).
- **Behavior:** `travel_time(d)`, `position_at(from, to, elapsed)`, `speed_at(from, to, elapsed)`,
  `braking_distance(speed)`, `can_stop_at(from, to, elapsed, floor)` (formulas in
  [research.md R7](research.md#r7-motion-model-formulas)).
- **Stateless:** every call is a pure function of its arguments.

## LookQueue (`elevator_core.rules`)

| Field | Type | Notes |
|---|---|---|
| `stops` | list of int | ordered floors, exactly the contract `queue` |
| `direction` | `"up"` / `"down"` / `"idle"` | current direction of travel |

**State transitions of `direction`:**

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> up: trip inserted, first stop above
    idle --> down: trip inserted, first stop below
    up --> down: stop popped, next stop below
    down --> up: stop popped, next stop above
    up --> idle: last stop popped
    down --> idle: last stop popped
```

**Invariants:**
- No floor appears twice in the same pass.
- For every inserted trip, its pickup floor precedes its dropoff floor.
- Every pickup is in a pass whose direction (or, at a turning point, the following pass's direction)
  equals the trip's direction (D1).
- `as_list()` returns a copy of `stops`.

## LineBuffer (`elevator_core.protocol`)

| Field | Type | Notes |
|---|---|---|
| `pending` | bytes | data after the last newline, kept until completed |

- `feed(chunk) → list of complete lines` (without `\n` or a trailing `\r`, empty lines dropped).

## Allocator (`elevator_core.allocation`, interface only)

- Base class with `on_config(config)`, `on_state(state)`, `on_request(request) → elevator_id`, each
  raising `NotImplementedError`. Implementations arrive in feature 002.

## AlgorithmSession (`elevator_core.protocol`)

| Field | Notes |
|---|---|
| `allocator` | an `Allocator` |
| `on_error` | callback `(message: str)`, default prints |

- **Dispatch table:** `config` → `on_config`, `state` → `on_state`, `request` → `on_request` and a
  `Response` dict is returned, `response` / `unknown` / malformed → `on_error`, return `None`.

## ContractError (`contract_io`)

- Exception with a human-readable message naming the offending element and rule (FR-003).
