# Implementation Plan: What-If Experiments Beyond the Contract

**Branch**: `011-what-if` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

## Summary

- **Prefer restricted** (US1): one new parameter, `prefer_restricted_s`, in
  `elevator_core.allocation.SmartAllocator`. It goes through the shared core, so it also works on
  `algo-server` and the ESP32. Off by default (research R1).
- **What-if package** `src/whatif/` (PC only, experiment-only, R2):
  - `queue_ops.without_trip`: removes a trip's stops from a LOOK queue where no other trip needs
    them (R4).
  - `WhatIfElevator(SimElevator)`: `park_to(floor)`, `unassign(trip)`, and arrival with no stops,
    which means waiting with doors closed (R3, R4).
  - `ReassigningSmart(SmartAllocator)`: `reconsider(request_id, now)`, which returns a better
    elevator or `None` and keeps its own models consistent (R5).
  - `WhatIfSimulation(Simulation)`: the parking policy, the reassignment pass after each request,
    buffered output with the final elevator in `ASSIGN`, and counters (R6).
- **Measurement:** `scripts/experiments.py` gets sections 5 and 6, and `docs/conclusions.md` gets
  a new section. D24 is recorded.

## Technical Context

**Language/Version**: Python ≥ 3.11 (CI 3.12). The prefer-restricted code is MicroPython-compatible.

**Primary Dependencies**: `simulator` (subclassed, not changed), `elevator_core`, `analysis`
(the checker in tests).

**Testing**: pytest; MicroPython runner for the shared-core test. TDD.

**Constraints**: the contract, the protocol, `Simulation`/`SimElevator` behaviour, `algo-server`
and the firmware are unchanged (FR-003). Experiments still finish in about a minute.

**Scale/Scope**: about 4 modules (about 350 lines), 3 test modules, and additions to the
experiments and conclusions.

## Constitution Check

| Principle | Check | Status |
|---|---|---|
| I. Contract immutable | Not touched. What-if output is still a valid contract `output.csv`. Ideas 2 and 3 live only in the what-if package. | ✅ |
| II. Any compliant algorithm runs | The normal simulator path is unchanged. | ✅ |
| III. Simulator inputs contract-only | The normal simulator is unchanged. The what-if simulation is a separate experiment class. | ✅ |
| IV. One allocation core | The prefer-restricted option is in the shared core, tested on both runtimes. Reassignment extends the core's allocator on the PC side only. | ✅ |
| V. Design before code, tests | Spec → plan → tasks. TDD. | ✅ |

## Project Structure

```text
src/elevator_core/allocation.py      SmartAllocator(prefer_restricted_s=0.0)
src/whatif/
├── __init__.py
├── queue_ops.py      without_trip
├── elevator.py       WhatIfElevator
├── allocator.py      ReassigningSmart
└── simulation.py     WhatIfSimulation, WhatIfResult
tests/unit/core/test_smart.py              + prefer-restricted tests (MicroPython style)
tests/unit/whatif/test_whatif_queue.py
tests/unit/whatif/test_whatif_elevator.py
tests/unit/whatif/test_whatif_run.py       options off = identical; checker passes; moves and parking happen
scripts/experiments.py                      + sections 5 and 6
docs/conclusions.md                         + "Can it be better?"
```
