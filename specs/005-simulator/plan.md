# Implementation Plan: Simulator

**Branch**: `005-simulator` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/005-simulator/spec.md`

## Summary

A discrete-event simulator, `src/simulator/`, that reads a contract config and request file and
talks to any algorithm through an `AlgorithmLink`: TCP in real runs, in-process in tests. It
operates the elevators by the fixed rules:

- motion (D8);
- LOOK with direction-aware pickups, using the same `elevator_core.rules` code as the algorithm
  (D1);
- doors and the stop sequence (D6, D7);
- capacity and retries (D4, D5);
- seeded boarding times (D2);
- the gap rules of D20.

It writes `output.csv` and `errors.log`, applies the timeout and abort rules (D10), and prints a
summary. `SimElevator` handlers return events and report their effects to a sink, so each rule is
unit-tested on its own (research R3).

## Technical Context

**Language/Version**: Python ≥ 3.11 (CI uses 3.12). PC only.

**Primary Dependencies**:
- Standard library: `heapq`, `random`, `math`, `socket`, `time`, `argparse`.
- `elevator_core.rules` and `elevator_core.protocol`.
- `contract_io` (validation, CSV).

**Storage**: input `config.json` and `requests.csv`; output `output.csv` and `errors.log`.

**Testing**: pytest for unit, simulation, integration (TCP with `algo_server`) and CLI tests.

**Target Platform**: PC (macOS/Linux, CI on Ubuntu).

**Project Type**: Simulation engine + CLI.

**Performance Goals**: one hour of `up_peak` (about 1,230 requests) in under 15 s over local TCP
(SC-004).

**Constraints**:
- Byte-identical output for identical inputs (principle III).
- No import of `elevator_core.allocation` (D14).
- The 5 s timeout and the abort thresholds are constants (P4).

**Scale/Scope**: about 8 modules (about 700 lines) and about 7 test modules.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|---|---|---|
| I. Contract immutable | It reads and writes only contract files and messages. `errors.log` is our own file, not a contract message, and is defined in D20. | ✅ |
| II. Any compliant algorithm runs / simulator makes no decisions | It talks to the algorithm only over the link, with contract messages. Every choice is the algorithm's `elevator_id`. Elevators follow the documented rules (D1, D8, D20). One failure never stops the run, and the abort rule applies only when the algorithm is clearly broken (D10). | ✅ |
| III. Simulator inputs contract-only | Inputs are `config.json` and `requests.csv` only. The CLI options are file paths and the algorithm address, not hidden parameters. Randomness comes from `seed`. The clock pauses while waiting. | ✅ |
| IV. One core, two targets | Not changed: the simulator reuses the shared rules on the PC. The algorithm stays behind the link. | ✅ |
| V. Design first, test-first, CI gate | The golden example (5.100 / 22.217) and every rule are tests written first. The integration tests run in CI. | ✅ |

**Result:** no violations.

**Post-design re-check:** D20 only fills gaps, consistent with the algorithm's existing
predictions. The data model adds no contract fields. Still ✅.

## Project Structure

### Documentation (this feature)

```text
specs/005-simulator/
├── plan.md
├── research.md          # R1–R10
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── simulator-api.md
│   ├── cli.md
│   └── errors-log.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
src/simulator/
├── __init__.py       # exports Simulation, TcpAlgorithmLink, InProcessAlgorithmLink
├── events.py         # EventQueue + event classes
├── trip.py           # Trip
├── kinematics.py     # time_to_cover, first_stoppable_floor
├── elevator.py       # SimElevator
├── links.py          # AlgorithmLink, TcpAlgorithmLink, InProcessAlgorithmLink, parse_address
├── records.py        # OutputWriter, ErrorLog
├── simulation.py     # Simulation, SimulationResult
├── cli.py
└── __main__.py
tests/unit/simulator/
├── sim_fixtures.py           # configs, RecordingSink, run helpers
├── test_sim_basics.py        # EventQueue, Trip, kinematics, no-allocation-import check
├── test_sim_elevator.py      # SimElevator rules
├── test_sim_run.py           # Simulation with InProcessAlgorithmLink: golden, determinism, patterns
├── test_sim_failures.py      # timeouts/invalid/abort with fake links
└── test_simulate_cli.py      # CLI
tests/integration/
└── test_simulate_tcp.py      # simulate + algo-server, slow/wrong/disconnecting servers, SC-004
pyproject.toml                # + simulate console script
```

**Structure Decision**:
- Follows low-level design §2 and D14.
- Test module names are prefixed (`test_sim_*`) to avoid pytest basename clashes, which already
  happened once with `test_cli.py` in feature 004.

## Complexity Tracking

No violations to justify.
