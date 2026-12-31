# Shared vectors (T3)

A **vector** is a fixed scenario: a list of contract messages (config, `ElevatorState`s,
`Request`s) and the `Response`s an algorithm must give. Vectors contain only contract messages, so
they check our algorithm on every runtime and can also be sent to another team's algorithm.
Format: [`vector-format.md`](../../specs/002-allocation-core/contracts/vector-format.md).

| Kind | Files | Made how |
|---|---|---|
| Hand-verified | `nearest-*.json`, `smart-*.json` | Each answer is computed by hand. The reasoning is in the vector's `description` and, with all numbers, in `tests/unit/core/test_nearest.py` / `test_smart.py` |
| Recorded | `recorded-smart-30.json`, `recorded-smart-learn-30.json`, `recorded-nearest-30.json` | `record_scenario.py`: 30 requests with self-simulated elevator states, recorded once on CPython, reviewed, frozen |

## Running

```bash
pytest tests/vectors                        # CPython: replies + every message is schema-valid
micropython tests/vectors/run_vectors.py    # MicroPython Unix port (same as the ESP32's runtime)
python tests/vectors/record_scenario.py --check   # the recorded files are still reproducible
```

Both runners print `PASS <name>` or `FAIL <name>: request <id> expected <E> got <E'>`.

## Rules

- File names: `<algorithm>-<topic>.json`, or `recorded-<algorithm>-<n>.json`.
- No vector may hinge on a cost gap between 0.005 and 0.015 (FR-020), where the ESP32's lower
  float precision could legitimately change the answer. `smart-tie` deliberately uses a gap below
  0.005, and the recorder refuses near-tie decisions.
- **Re-recording** (`python tests/vectors/record_scenario.py`) is done only on purpose, for example
  after an intended algorithm change. Any change to `expected` in a recorded file must be explained
  in the commit message.
