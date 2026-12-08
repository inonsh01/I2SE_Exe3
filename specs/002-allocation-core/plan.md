# Implementation Plan: Allocation Core

**Branch**: `002-allocation-core` | **Date**: 2026-12-08 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-allocation-core/spec.md`

## Summary

Add the two allocation algorithms to the shared core (`elevator_core.allocation`). Both implement
the `Allocator` interface from feature 001.

- **`NearestAllocator`:** the baseline (A5).
- **`SmartAllocator`:** marginal cost (A1), gradual priority (A2), excludes elevators predicted
  full (A3), and treats costs within 0.01 as ties broken by config order (A4).

The smart algorithm rests on two supporting pieces:

- **`ElevatorModel`:** the algorithm's picture of one elevator. It is synced from every
  `ElevatorState`; which passengers boarded is inferred from served stops (research R3).
- **`Timeline`:** predicted pickup and dropoff times, built with the shared motion model and LOOK
  queue (R4).

Shared JSON vectors in `tests/vectors/` run on CPython (pytest) and on the MicroPython Unix port,
and are added to CI. A self-simulating recorder produces the recorded 30-request scenario (R8).

## Technical Context

**Language/Version**:
- Python ≥ 3.11 (CI uses 3.12).
- MicroPython 1.2x for everything in `elevator_core`.

**Primary Dependencies**:
- The shared core uses the standard library only (`math`, `json`).
- `contract_io` (from 001) is used only in PC tests, to validate vectors.
- The recorder uses `random` (CPython only).

**Storage**: JSON vector files in `tests/vectors/`.

**Testing**:
- pytest, plus `tests/mpy_runner.py` for unit tests.
- `tests/vectors/run_vectors.py` for the vectors on both runtimes.

**Target Platform**: The PC now. The ESP32 later, with the same module unchanged.

**Project Type**: Library (shared core) plus test data.

**Performance Goals**: One decision with 4 elevators × 20 passengers in under 50 ms on CPython
(SC-005).

**Constraints**:
- MicroPython subset: no `copy`, `dataclasses` or `enum`, and no logic that relies on dict order
  (001 R6, 002 R6).
- Same replies on both runtimes (FR-020).

**Scale/Scope**: 1 source module (about 350 lines), 5 unit-test modules, about 12 vectors.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|---|---|---|
| I. Contract immutable | The algorithm reads and writes only contract messages. Passenger records and timelines are internal, and vectors contain only schema-valid contract messages. | ✅ |
| II. Any compliant algorithm runs / simulator makes no decisions | The algorithm decides only the elevator. Stop order, motion and doors come from the shared rules. Vectors are pure contract messages, so they can test other teams' algorithms too. | ✅ |
| III. Simulator inputs contract-only | Algorithm parameters (`W`, tolerance, switches) are constructor arguments, never read from the simulation input (FR-014). | ✅ |
| IV. One core, two targets | All of `allocation.py` follows the MicroPython subset. Unit tests and vectors run on both runtimes in CI, with no vector near the tie tolerance. | ✅ |
| V. Design first, test-first, CI gate | Tests and vectors are written before the code. The contract-example timeline (5.100 / 22.217) is a test. CI is extended. | ✅ |

**Result:** no violations.

**Post-design re-check:** [data-model.md](data-model.md) and [contracts/](contracts/) add no
contract fields. `last_decision` is diagnostics only, never sent. Still ✅.

## Project Structure

### Documentation (this feature)

```text
specs/002-allocation-core/
├── plan.md
├── research.md          # R1–R9
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── allocation-api.md
│   └── vector-format.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
src/elevator_core/
└── allocation.py          # Allocator (001), AssignedPassenger, CostFunction, Timeline,
                           # ElevatorModel, NearestAllocator, SmartAllocator, ALGORITHMS
tests/
├── unit/core/             # MicroPython-compatible style
│   ├── alloc_fixtures.py  # small configs/specs and message builders shared by tests
│   ├── test_cost.py
│   ├── test_timeline.py
│   ├── test_elevator_model.py
│   ├── test_nearest.py
│   └── test_smart.py
├── unit/test_allocation_performance.py   # pytest only (SC-005)
├── vectors/
│   ├── README.md
│   ├── *.json             # hand-verified and recorded vectors
│   ├── vector_runner.py   # run_vector(): shared by both runtimes
│   ├── run_vectors.py     # CLI runner (MicroPython and CPython)
│   ├── test_vectors.py    # pytest: one test per vector + schema validation
│   └── record_scenario.py # CPython tool: self-simulated recorded scenario (R8)
└── mpy_runner.py          # + new unit modules
scripts/test_all.sh        # + vector run on MicroPython
.github/workflows/tests.yml  # + vector step in the micropython job
```

**Structure Decision**:
- All new logic goes in the existing shared module, as in low-level-design §1.2.
- Vectors live where [testing-strategy §2.3](../../docs/design/testing-strategy.md) puts them.
- The `tests/vectors/README.md` placeholder from 001 is replaced with real content.

## Complexity Tracking

No violations to justify.
