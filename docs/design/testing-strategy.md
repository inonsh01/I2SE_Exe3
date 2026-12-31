# Testing Strategy – Smart Elevator Allocation System

Phase 4 deliverable (assignment item 9). Decision IDs refer to [`decisions.md`](decisions.md).
Component and class names follow [`low-level-design.md`](low-level-design.md).

Goal: prove that the system does what the design says, and keep it that way after every change.

---

## 1. Approach: Test-Driven Development (T1)

For the elevator core and the simulator, tests are written **before** the code:

1. Write a test from the design (e.g. "a 7-floor trip on E1 takes 11.417 s", from D8).
2. Run it and see it **fail**, because the code does not exist yet.
3. Write the minimal code that makes it pass.
4. Move to the next test.

The design documents already contain the expected answers (formulas, the contract example, the
decisions), so most tests come straight from them. Spec Kit's `tasks.md` orders test tasks before
implementation tasks.

For the GUI, the calculations (`ReplayTimeline`) are tested the same way. The drawing itself is
checked visually.

**Tool:** `pytest`.

---

## 2. Test Levels

| Level | What it checks | Runs |
|---|---|---|
| 1. Unit | One small piece in isolation | Every change, CI |
| 2. Golden | The contract example end to end | Every change, CI |
| 3. Shared vectors | Same allocation answers on CPython and MicroPython | Every change, CI (+ ESP32 manually) |
| 4. Integration | Several components together, including real TCP | Every change, CI |
| 5. Invariants | Rules that must hold in every run, on many random runs | Every change, CI (few seeds) |
| 6. Hardware | The real ESP32 over WiFi | Before demos and after uploading code |

Separately from testing, the **experiments** (smart vs baseline, effect of priority and capacity
switches) measure how good the algorithm is. They belong to the results and conclusions (item 12).

### 2.1 Unit tests (examples)

| Component | Examples |
|---|---|
| `rules.MotionModel` | Trapezoid trip (7 floors on E1 = 11.417 s); triangle trip (1 floor on E1 = 3.651 s); `position_at` at start, middle and end; `can_stop_at` just inside and outside braking distance |
| `rules.LookQueue` | Insert in the current direction; insert behind the elevator (served on the way back); no duplicate stops; `as_list` matches contract `queue`; inferred direction |
| `rules.ElevatorSpec` | `Floors` range and array forms; `serves` |
| `allocation.CostFunction` | Linear part only when `use_priority` is off; quadratic example from allocation-method §3 |
| `allocation.SmartAllocator` | Each example in allocation-method §3; full elevator costs its return, last place taken from a waiting passenger, all full → cheapest (A3); tie → config order (A4) |
| `allocation.NearestAllocator` | Nearest wins; tie → config order; only elevators serving `src` and `dst` |
| `allocation.DirectionalNearestAllocator` | Idle or approaching in the right direction wins over closer; none suitable → nearest |
| `protocol` | `classify` for each message shape; `LineBuffer` with messages split across chunks and several messages in one chunk; `AlgorithmSession` dispatch |
| `contract_io` | Example config is valid; each contract §13 rule violated once → clear `ContractError`; CSV header, sorting, 3 decimals (D18) |
| `generator` | Same seed → same file; sorted output; only valid `(src, dst)` pairs; trip mix of each pattern within tolerance over many draws; default rate from `occupants` |
| `simulator.SimElevator` | Each handler returns the expected events (e.g. idle at floor 0 + trip to 7 → `DoorsOpen` at +2.0); exits before boardings (D7); retry IDs `R5-2`, `R5-3` (D4) |
| `simulator.EventQueue` | Time order; same-time events in scheduling order (D19) |
| `simulator` failures | Timeout and invalid response → `errors.log`; abort after 10 consecutive failures; abort above 50% after 20 requests (D10) |
| `analysis` | Retry linking; metric values on a small hand-made `output.csv` |
| `gui.ReplayTimeline` | Positions reconstructed between stops match `MotionModel` |

### 2.2 Golden test (D6, D18)

The contract §12 example with `std = 0` (boarding exactly 1.2 s): expect `ASSIGN` 3.100,
`PICKUP` 5.100 and `DROPOFF` 22.217, each within 0.001. The contract shows 22.22, which is the same
value rounded to 2 decimals.

### 2.3 Shared vectors (T3)

A vector is a small, fixed scenario: **contract messages in → expected `Response`s out**, stored as
JSON in `tests/vectors/`:

```json
{
  "name": "Full elevator excluded even when closer",
  "messages": [ { "seed": 1, "building": { "...": "..." } },
                { "elevator_id": "E1", "time_s": 10, "floor": 2, "queue": [5], "persons": 13 },
                { "elevator_id": "E2", "time_s": 10, "floor": 9, "queue": [], "persons": 0 },
                { "request_id": "R7", "time_s": 10, "src": 3, "dst": 8 } ],
  "expected": [ { "request_id": "R7", "elevator_id": "E2" } ]
}
```

| Kind | Created | Checks |
|---|---|---|
| **Hand-verified** | Scenarios with an obvious, hand-computed answer (the allocation-method examples, A3, A4) | The algorithm is correct |
| **Recorded** | A larger scenario run once on CPython, reviewed, then frozen | PC and ESP32 never drift apart, and no change alters behavior unintentionally |

No vector is placed near the 0.01 tie tolerance, where the ESP32's lower float precision could
legitimately differ (A4).

Vectors run in three places:

| Where | How | When |
|---|---|---|
| CPython | `pytest` | Every change, CI |
| MicroPython on the PC (Unix port) | `micropython tests/vectors/run_vectors.py` (plain runner, since MicroPython has no `pytest`) | Every change, CI |
| Real ESP32 | `tests/hardware/run_checks.py` sends each vector over WiFi to `192.168.4.1:5000` | Hardware checklist |

Because vectors are pure contract messages, they can also be run against another team's algorithm.

### 2.4 Integration tests

- Simulator + `InProcessAlgorithmLink` (no network) on small scenarios.
- Simulator + `algo_server` over real TCP on localhost, including a server that answers late
  (timeout) or invalidly (D10).
- Full pipeline: `generate` → `simulate` → `check-run` → `analyze`.
- `algo_server` restarted between runs: each connection gets a fresh allocator.

### 2.5 Invariants (T2)

The simulator is run on many random scenarios (different seeds, building sizes, patterns). After
each run, nine rules are checked **from the files alone** (`config.json`, `requests.csv`,
`output.csv`, `errors.log`):

| # | Invariant | Catches |
|---|---|---|
| 1 | **No lost passenger:** every request has `ASSIGN`, `PICKUP` and `DROPOFF`, or is in `errors.log`, or has a completed retry chain | A passenger forgotten in a queue |
| 2 | **Time order:** `ASSIGN ≤ PICKUP ≤ DROPOFF`, and `ASSIGN` equals the request time | Events out of order |
| 3 | **Right floors:** `PICKUP` at `src`, `DROPOFF` at `dst`, and the elevator serves both | Wrong dropoff floor |
| 4 | **Same elevator:** one request's three events use one elevator | Passenger jumping cars |
| 5 | **Capacity:** reconstructed on-board count never exceeds `max_persons` | Overloaded car |
| 6 | **No teleporting:** between two stops of an elevator, at least door times + `travel_time` passed | Arriving too fast |
| 7 | **One place at a time:** no two events of one elevator at the same time on different floors | Car in two places |
| 8 | **Reproducible:** same inputs → byte-identical `output.csv` | Randomness not from `seed` |
| 9 | **Format:** every row matches the schema, exact header, 3 decimals | Unreadable file for other teams |

The checker is also a standalone tool, so it can validate any team's output:

```bash
check-run --config building.json --requests requests.csv --output output.csv [--errors errors.log]
```

In CI, invariants run on a small number of seeds to stay fast. Locally, more seeds can be run.

### 2.6 Hardware tests (T5)

The real ESP32 is checked with a fixed checklist:
[`docs/testing/hardware-checklist.md`](../testing/hardware-checklist.md). Checks 3, 4, 5 and 8 are
automated by one script. Checks 1, 2, 6 and 7 need hands on the board.

---

## 3. Running the Tests

| What | Command |
|---|---|
| All CPython tests | `pytest` |
| Vectors on MicroPython (PC) | `micropython tests/vectors/run_vectors.py` |
| Both | `scripts/test_all.sh` |
| Check any run's files | `check-run --config … --requests … --output …` |
| Hardware checks 3, 4, 5, 8 | `python tests/hardware/run_checks.py --host 192.168.4.1` |

### Continuous integration (T4)

GitHub Actions (`.github/workflows/tests.yml`) runs `pytest` (including invariants on a few seeds)
and the MicroPython vectors:
- on **every push to every branch**,
- on **every pull request to `main`** (tests the merge result),
- and **manually** from the GitHub UI.

Hardware tests and GUI visuals are not run in CI.

---

## 4. Test Layout

```
tests/
  unit/              one file per module (test_motion.py, test_look_queue.py, ...)
  golden/            contract example test
  vectors/           shared JSON vectors + run_vectors.py (CPython and MicroPython)
  integration/       multi-component and TCP tests
  invariants/        randomized runs (the checker itself is src/analysis/checker.py, `check-run`)
  hardware/          run_checks.py (needs the ESP32)
  fixtures/          small configs, requests and outputs used by tests
```
