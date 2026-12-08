# Quickstart: Allocation Core (002)

API: [contracts/allocation-api.md](contracts/allocation-api.md). Vector format:
[contracts/vector-format.md](contracts/vector-format.md).

## Setup

Same as feature 001 (`pip install -e ".[dev]"`, MicroPython Unix port installed).

## Validation scenarios

| # | Run | Expected |
|---|---|---|
| 1 | `pytest` | All tests pass, including one test per vector file |
| 2 | `micropython tests/mpy_runner.py` | Shared-core unit tests (including allocation) pass |
| 3 | `micropython tests/vectors/run_vectors.py` | Every vector prints `PASS`, exit code 0 |
| 4 | `scripts/test_all.sh` | Runs 1–3, exit code 0 |
| 5 | `pytest -k contract_example_timeline` | Predicted pickup 5.100, dropoff 22.217 |
| 6 | Edit one `expected` elevator in a vector and run 3 | `FAIL <name>: request <id> expected … got …`, non-zero exit. Revert afterwards. |
| 7 | `python tests/vectors/record_scenario.py --check` | Re-recording gives exactly the committed recorded vectors |
| 8 | Push | CI is green, and the MicroPython job shows the vector run |

## Covered success criteria

SC-001 (1, 3), SC-002 (3, 7), SC-003 (5), SC-004 (1: worked-example vector), SC-005 (1: performance
test), SC-006 (6, 8).
