# Implementation Plan: Request Generator

**Branch**: `003-request-generator` | **Date**: 2026-12-08 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-request-generator/spec.md`

## Summary

Add a PC-only package, `src/generator/`, that turns a contract `config.json` into a contract
`requests.csv`:

- **Arrivals:** a Poisson process at a constant rate (D3).
- **Trips:** one of four traffic patterns, drawn only from floor pairs that some elevator serves.
- **Randomness:** a single RNG seeded from the config.
- **Output:** written with the existing `contract_io.write_requests`.

A `generate` console script wraps the library. The RNG uses only `random()` (research R2), and
arrival times are strictly increasing (R3), so the same inputs give a byte-identical file on every
Python version.

## Technical Context

**Language/Version**: Python ≥ 3.11 (CI uses 3.12). PC only, so it is not part of the MicroPython
subset.

**Primary Dependencies**:
- Standard library: `random`, `math`, `argparse`.
- `contract_io` (feature 001), for config validation and for writing the CSV.

**Storage**: input `config.json`, output `requests.csv` (contract §11).

**Testing**: pytest, deterministic with fixed seeds (research R7).

**Target Platform**: PC (macOS/Linux, CI on Ubuntu).

**Project Type**: Library + CLI.

**Performance Goals**: one hour of peak traffic for the example building in under 2 s (SC-005).

**Constraints**:
- Byte-identical output for identical inputs (FR-003).
- No file is written on error (FR-015).
- No contract changes (P1).

**Scale/Scope**: 4 source modules (about 200 lines), 4 test modules.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|---|---|---|
| I. Contract immutable | Output is a contract `requests.csv` written by the 001 writer. Input is a contract config validated by the 001 reader. No new fields. | ✅ |
| II. Any compliant algorithm runs / simulator makes no decisions | The generator only produces input data, which any contract-compliant simulator or algorithm can consume. | ✅ |
| III. Simulator inputs contract-only | Generator options (pattern, rate, duration) shape the file, but the simulator still sees only `config.json` + `requests.csv`. | ✅ |
| IV. One core, two targets | Not applicable: the generator never runs on the ESP32 and is kept out of `elevator_core`. | N/A |
| V. Design first, test-first, CI gate | Tests are written before the code, and the new tests join the existing CPython CI job. | ✅ |

**Result:** no violations.

**Post-design re-check:** [data-model.md](data-model.md) and [contracts/](contracts/) add no
contract fields, and the files they describe pass the 001 reader by construction. Still ✅.

## Project Structure

### Documentation (this feature)

```text
specs/003-request-generator/
├── plan.md
├── research.md          # R1–R7
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── generator-api.md
│   └── cli.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
src/generator/
├── __init__.py        # exports RequestGenerator, PATTERNS, pattern_for, default_rate
├── patterns.py        # TrafficPattern, TripTable, PATTERNS, pattern_for, lobby_floor
├── generator.py       # RequestGenerator, default_rate
├── cli.py             # main(argv) -> exit code
└── __main__.py        # python -m generator
tests/unit/generator/
├── test_patterns.py   # lobby rule, valid pairs, trip mixes (US2)
├── test_rate.py       # default rate, Poisson count and gaps (US3)
├── test_generator.py  # contract validity, reproducibility, IDs, duration (US1)
└── test_cli.py        # options, errors, no file on error, summary (US4)
pyproject.toml         # + generator package, + [project.scripts] generate
```

**Structure Decision**:
- A separate top-level package, following D14 and low-level-design §3.
- It stays out of `elevator_core` so the shared core remains MicroPython-only.
- `tests/mpy_runner.py` is not touched.

## Complexity Tracking

No violations to justify.
