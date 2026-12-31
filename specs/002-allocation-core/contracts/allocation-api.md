# Interface Contract: `elevator_core.allocation`

Shared and MicroPython-compatible. It extends the `Allocator` interface from
[feature 001](../../001-core-foundation/contracts/elevator-core-api.md). Data shapes are given in
[data-model.md](../data-model.md).

```text
class Allocator:                                   # unchanged from 001
    .on_config(config) / .on_state(state) / .on_request(request) -> str

class CostFunction:
    # wait_scale is 1200 since the review (A2, docs/design/decisions.md)
    CostFunction(wait_scale=120, use_priority=True)
    .passenger_cost(request_time, pickup, dropoff) -> float
        (dropoff - request_time) + ((pickup - request_time)^2 / wait_scale if use_priority else 0)
    .total(timeline, passengers) -> float

class AssignedPassenger:
    AssignedPassenger.from_request(request: dict) -> AssignedPassenger

class Timeline:
    .pickup_time(request_id) -> float
    .dropoff_time(request_id) -> float
    .is_full_at_pickup(request_id) -> bool
    .request_ids() -> list[str]                    # commit order
    .stop_times() -> list[(floor, doors_open)]     # per stop, queue order (used by the recorder)

class ElevatorModel:
    ElevatorModel(spec: ElevatorSpec)
    .sync(state: dict) -> None                     # research R3
    .with_request(request: dict) -> ElevatorModel  # copy; original unchanged
    .commit(request: dict) -> None
    .timeline(now: float) -> Timeline              # research R4
    .on_board_count() -> int                       # persons if reported, else own count
    .floor, .time, .queue (LookQueue), .passengers, .spec

class NearestAllocator(Allocator):
    NearestAllocator()

class SmartAllocator(Allocator):
    SmartAllocator(wait_scale=120, tie_tolerance=0.01, use_priority=True, use_capacity=True)
    .last_decision -> list[(elevator_id, marginal_cost, full)]

ALGORITHMS = {"smart": SmartAllocator, "nearest": NearestAllocator}
```

**Behavior guarantees**
- `on_request` returns the id of an elevator serving both `src` and `dst`, or raises `ValueError`
  if none exists. The session reports it and sends no reply.
- `on_request` before `on_config` raises `RuntimeError`.
- `on_state` for an unknown `elevator_id` is ignored.
- Determinism: the same message sequence always gives the same replies, on both runtimes, as long as
  no decision falls near the tie tolerance (FR-020).
