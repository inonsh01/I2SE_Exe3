# Data Model: Allocation Core (002)

Entities from [spec.md](spec.md) "Key Entities". All of them live in `elevator_core.allocation` and
are internal to the algorithm. The only data crossing the algorithm's boundary are the contract
messages (`SimulationConfig`, `ElevatorState`, `Request` in; `Response` out), unchanged (P1).

---

## AssignedPassenger

| Field | Type | Notes |
|---|---|---|
| `request_id` | str | from `Request.request_id` |
| `request_time` | float | from `Request.time_s` |
| `src`, `dst` | int | from the request |
| `direction` | `"up"` / `"down"` | `up` if `dst > src` |
| `status` | `"waiting"` / `"on_board"` | starts `waiting` |
| `pickup_time` | float or None | set when boarded (research R3) |

**State transitions:**

```mermaid
stateDiagram-v2
    [*] --> waiting: commit
    waiting --> on_board: src served, leaving in own direction
    waiting --> [*]: stops left the reported queue (stale / full, D4)
    on_board --> [*]: dst served
    on_board --> [*]: persons correction or dst left the queue
```

## ElevatorModel

| Field | Type | Notes |
|---|---|---|
| `spec` | `ElevatorSpec` | from feature 001, immutable |
| `motion` | `MotionModel` | from feature 001 |
| `floor` | int | last reported floor (initially `spec.initial_floor`) |
| `time` | float | last reported `time_s` (initially 0.0) |
| `queue` | `LookQueue` | last reported queue plus committed insertions |
| `passengers` | list of `AssignedPassenger` | commit order (research R2) |
| `persons` | int or None | last reported `persons`, if any |

**Behavior:** `sync(state)` (research R3), `with_request(request)` returns a copy (R6),
`commit(request)`, `timeline(now)`, `on_board_count()`.

**Invariants:**
- The queue contains every remaining stop of every passenger, in LOOK order.
- A waiting passenger's `src` comes before its `dst` in the queue.
- `with_request` never changes the original.

## Timeline

| Field | Type | Notes |
|---|---|---|
| per passenger | `(pickup, dropoff, full)` | pickup/dropoff = predicted doors-open times (D6); for on-board passengers `pickup` is their real `pickup_time` |

**Behavior:** `pickup_time(id)`, `dropoff_time(id)`, `is_full_at_pickup(id)`, `request_ids()`.
Built by `ElevatorModel.timeline(now)` (research R4). Immutable once built.

## CostFunction

| Field | Default | Notes |
|---|---|---|
| `wait_scale` | 120 | `W` in A2 (later 1200, see `docs/design/decisions.md`) |
| `use_priority` | True | off → no quadratic term |

**Behavior:** `passenger_cost(request_time, pickup, dropoff)`, `total(timeline, passengers)`.

## NearestAllocator

- Holds one `ElevatorModel` per config elevator, in config order (floors only matter).
- `on_request` → the closest serving elevator by `|floor − src|`, ties by config order (A5).

## SmartAllocator

| Parameter | Default | Notes |
|---|---|---|
| `wait_scale` | 120 | passed to `CostFunction` |
| `tie_tolerance` | 0.01 | A4 |
| `use_priority` | True | A2 switch |
| `use_capacity` | True | A3 switch |

- Holds one `ElevatorModel` per config elevator, in config order.
- `last_decision`: list of `(elevator_id, marginal_cost, full)` for the last request (diagnostics only).

## Vector (test data, `tests/vectors/*.json`)

| Field | Type | Notes |
|---|---|---|
| `name` | str | unique, used in failure messages |
| `description` | str | what is checked and why the answer is right |
| `algorithm` | `"smart"` / `"nearest"` | key of `ALGORITHMS` |
| `params` | object | constructor parameters, may be empty |
| `messages` | list | contract messages only, in order |
| `expected` | list | `Response`s in order |
