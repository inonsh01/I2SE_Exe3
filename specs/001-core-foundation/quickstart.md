# Quickstart: Core Foundation (001)

How to prove the feature works. API details: [contracts/](contracts/). Entities:
[data-model.md](data-model.md).

## Prerequisites

- Python ≥ 3.11
- MicroPython Unix port: `brew install micropython` (macOS) or `sudo apt-get install micropython`
  (Ubuntu)

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Validation scenarios

| # | Run | Expected |
|---|---|---|
| 1 | `pytest` | All tests pass |
| 2 | `micropython tests/mpy_runner.py` | Every shared-module test prints `PASS`, exit code 0 |
| 3 | `scripts/test_all.sh` | Runs 1 and 2, exit code 0 |
| 4 | `pytest tests/golden` | Motion part of the contract example: 7 floors on E1 = 11.417 s |
| 5 | `python -c "from contract_io import load_config; c = load_config('contracts/example.config.json'); print(len(c['building']['elevators']))"` | Prints `2` |
| 6 | Copy the example config, change E2's `initial_floor` to 5, and load it | `ContractError` naming `E2` and floor 5 |
| 7 | Push the branch to GitHub | A ✅ appears next to the commit within 5 minutes (both CI jobs) |
| 8 | Push a commit with a deliberately failing test | A ❌ appears, naming the failing test. Revert afterwards. |

## Covered success criteria

SC-001 (scenarios 1, 6), SC-002 and SC-004 (1), SC-003 (4), SC-005 (1, 2), SC-006 (7, 8),
SC-007 (3).
