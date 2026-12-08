# Implementation Plan: Core Foundation

**Branch**: `001-core-foundation` | **Date**: 2026-12-08 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-core-foundation/spec.md`

## Summary

Build the base that every later feature depends on:

- **Contract I/O** (`contract_io`, PC only) reads, writes and validates `config.json`,
  `requests.csv` and `output.csv`. Validation uses the class schema and the contract's §13 rules.
  Times are written with 3 decimals.
- **Shared elevator rules** (`elevator_core.rules`) run unchanged on CPython and MicroPython:
  - `ElevatorSpec`
  - `MotionModel`, with trapezoid and triangle travel time, position, speed and braking
  - `LookQueue`, with LOOK ordering and direction-aware pickups (D1)
- **Shared protocol** (`elevator_core.protocol`): classification by shape, JSON-line framing,
  `LineBuffer`, and `AlgorithmSession` dispatching to an `Allocator` interface.
- **Test infrastructure:** pytest on CPython, a small runner for the same tests on the MicroPython
  Unix port, and GitHub Actions CI.

Allocation algorithms are out of scope; they come in feature 002. Technical choices are in
[research.md](research.md) (R1–R10).

## Technical Context

**Language/Version**:
- Python ≥ 3.11 (CI uses 3.12).
- MicroPython 1.2x for the shared core (the Unix port in tests, the ESP32 later).

**Primary Dependencies**:
- `jsonschema`, used only by `contract_io`.
- `pytest` (dev).
- The shared core uses the standard library only (R6).

**Storage**: Files (contract JSON and CSV).

**Testing**: pytest (CPython), plus `tests/mpy_runner.py` on the MicroPython Unix port.

**Target Platform**: macOS/Linux PC. The shared core also runs on the ESP32 (MicroPython).

**Project Type**: Library plus CI.

**Performance Goals**: Local test suite in under 1 minute. CI result within 5 minutes of a push
(SC-006).

**Constraints**:
- `elevator_core` is limited to the MicroPython-compatible subset (R6).
- The contract files are never modified (P1).
- Times have 3 decimals; the golden-test tolerance is 0.001.

**Scale/Scope**: 2 packages, about 6 source modules, about 10 test modules.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|---|---|---|
| I. Contract immutable | `contracts/` is only read. The schema is loaded in place (R2), and all §13 rules are enforced (R3). | ✅ |
| II. Any compliant algorithm runs | The protocol carries pure contract messages, classified by shape. The `Allocator` is an interface only, and the core takes no allocation decisions. | ✅ |
| III. Simulator inputs contract-only | No new input files or settings are introduced. | ✅ (N/A for the simulator itself) |
| IV. One core, two targets | `elevator_core` follows the MicroPython subset. The same tests run on CPython and the MicroPython Unix port (R5). Shared vectors arrive with feature 002. | ✅ |
| V. Design first, test-first, CI gate | The design docs come before code, and tasks follow TDD. The golden motion check is 7 floors = 11.417 s. CI runs on push, PR and manual triggers (R10). | ✅ |

**Result:** no violations. Complexity Tracking is empty.

**Post-design re-check (after Phase 1):** [data-model.md](data-model.md) and
[contracts/](contracts/) keep contract shapes as plain dicts and add no contract fields. The shared
modules import only `math` and `json`. Still ✅.

## Project Structure

### Documentation (this feature)

```text
specs/001-core-foundation/
├── plan.md              # This file
├── research.md          # Phase 0 (R1–R10)
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/
│   ├── elevator-core-api.md
│   └── contract-io-api.md
├── checklists/requirements.md
└── tasks.md             # Phase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
pyproject.toml                      # src layout; extras [dev]: pytest, jsonschema
src/
├── elevator_core/                  # shared, MicroPython-compatible
│   ├── __init__.py
│   ├── rules.py                    # floors_from_contract, ElevatorSpec, MotionModel, LookQueue
│   ├── protocol.py                 # classify, encode, decode, LineBuffer, AlgorithmSession
│   └── allocation.py               # Allocator interface (implementations in 002)
└── contract_io/                    # PC only
    ├── __init__.py
    ├── errors.py                   # ContractError
    ├── config.py                   # load_config, check_config (schema + §13 rules 1–5, 7)
    ├── csv_files.py                # read/write_requests, OutputCsvWriter, read_output
    └── validation.py               # validate_response (rule 8)
tests/
├── unit/
│   ├── core/                       # MicroPython-compatible style
│   │   ├── helpers.py              # approx()
│   │   ├── test_spec.py
│   │   ├── test_motion.py
│   │   ├── test_look_queue.py
│   │   └── test_protocol.py
│   └── contract_io/                # pytest
│       ├── test_config.py
│       ├── test_csv_files.py
│       └── test_validation.py
├── golden/test_contract_example_motion.py
├── fixtures/                       # valid and broken configs / CSVs
├── vectors/  integration/  invariants/  hardware/   # placeholders for later features
└── mpy_runner.py
scripts/test_all.sh
.github/workflows/tests.yml         # jobs: cpython (3.12), micropython (apt)
```

**Structure Decision**: one installable Python project with a `src/` layout (R1). It follows the
folder layout in [architecture.md](../../docs/design/architecture.md) and the test layout in
[testing-strategy.md](../../docs/design/testing-strategy.md). Later features add packages
(`simulator`, `generator`, `algorithm`, `gui`, `firmware`) next to these two.

## Complexity Tracking

No violations to justify.
