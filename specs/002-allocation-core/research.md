# Research: Allocation Core (002)

Decisions taken while planning feature 002. Project-wide decisions are in
[`docs/design/decisions.md`](../../docs/design/decisions.md). Feature 001 decisions (packaging,
MicroPython subset, test runner) are in [`../001-core-foundation/research.md`](../001-core-foundation/research.md)
and still apply.

---

## R1. Where the code lives

- **Decision:** everything goes in `src/elevator_core/allocation.py`, next to the existing
  `Allocator` interface:
  - `CostFunction`
  - `Timeline`
  - `ElevatorModel`
  - `NearestAllocator`
  - `SmartAllocator`
  - a name-to-class table `ALGORITHMS = {"smart": …, "nearest": …}`
- **Rationale:** it matches low-level-design §1.2. It also means one module to copy to the ESP32,
  and the later PC server and firmware can pick an algorithm by name.
- **Alternatives:** a separate `prediction.py` for model and timeline. That gives smaller files, but
  the two always change together with the allocators, and it adds another import on the
  microcontroller.

## R2. Passenger records and ordering

- **Decision:**
  - An assigned passenger is a small class `AssignedPassenger` with these fields:
    - `request_id`
    - `request_time`
    - `src`
    - `dst`
    - `direction`
    - `status` (`"waiting"` or `"on_board"`)
    - `pickup_time` (set when boarded)
  - Each `ElevatorModel` keeps its passengers in a **list**, in commit order.
- **Rationale:**
  - A list gives a deterministic order on both runtimes. Feature 001 R6 says not to rely on dict
    order in logic.
  - Commit order is also the boarding order when room is short: whoever was assigned first boards
    first.

## R3. Syncing a model from `ElevatorState` (which stops were served)

- **Decision:** on `sync(state)`:
  1. **Served stops.** Let `old` be the model's queue and `new` the reported queue. The simulator
     only removes stops from the front, and the algorithm itself commits every insertion, so
     normally `new == old[k:]` for some `k`. The served stops are `old[:k]`, with the smallest such
     `k`. If no `k` matches (another team's simulator orders stops differently), the served stops
     are the floors of `old` missing from `new`, counted as a multiset and taken in `old` order.
  2. **Exits, then boarding, per served stop in order (D7):**
     - On-board passengers whose `dst` is the stop are removed.
     - Waiting passengers whose `src` is the stop board, but only if the elevator **leaves that stop
       in the passenger's direction**. "Leaving direction" means the direction from the stop to the
       next floor in `old`, or to `new[0]` when the stop was the last served one. This is what makes
       pickups direction-aware (D1): a down passenger at floor 8 does not "board" when the elevator
       passes 8 on its way up.
     - Boarders get `pickup_time = state.time_s`.
  3. **Capacity correction:** if `persons` is present and fewer people are on board than the model
     counts, the most recently boarded passengers are removed. They found the elevator full and will
     return as new requests (D4).
  4. **Stale passengers:** any passenger whose remaining stops are not in `new`, in order, is
     removed. A waiting passenger needs `src`, then `dst`. An on-board passenger needs `dst`.
  5. The model's floor and time are replaced, and the queue becomes `LookQueue(new, direction)`.
     The direction is inferred as in D9 (`new[0]` above or below the floor, or `new[1]` if
     `new[0]` is the current floor, else idle).
- **Rationale:** the contract gives the algorithm only `floor`, `queue` and an optional `persons`.
  These rules recover passenger status from that alone, and they never depend on the `R5-2` ID
  format (spec Assumptions).
- **Check:**

  | Old queue | Reported (floor, queue) | Served | Effect |
  |---|---|---|---|
  | `[7, 10, 8, 2]`, A waiting 8→2 | (7, `[10, 8, 2]`) | `[7]` | A still waiting |
  | `[7, 10, 8, 2]`, A waiting 8→2 | (8, `[2]`) | `[7, 10, 8]` | A boards at 8 (leaving down toward 2) |
  | `[8, 10]`, B waiting 8→10, C waiting 8→2 (future down pass) | (8, `[10, 8, 2]`) | `[8]` | B boards, C does not (leaving up) |

## R4. Timeline walk

- **Decision:** follow allocation-method §2.2 exactly. Start at `t = max(model.time, now)` from
  `model.floor` with `load = persons if known else number on board`. For each stop in the queue:
  1. `t += travel_time(|stop − floor|)`, then `t += door_open_s`. This is the doors-open moment,
     recorded as DROPOFF for exits and PICKUP for boarders (D6).
  2. **Exits:** each on-board passenger with `dst == stop` adds the mean boarding time and lowers
     `load` by 1.
  3. **Boarding:** for each waiting passenger, in commit order, with `src == stop` and leaving
     direction equal to theirs:
     - If `load ≥ max_persons`, mark them **full at pickup**. They add no time (FR-007), but their
       later dropoff is still recorded at the doors-open time of their `dst` stop. This keeps a
       comparable cost when every elevator is full (A3).
     - Otherwise they add the mean boarding time and raise `load` by 1.
  4. `t += door_close_s`, and the floor becomes the stop.
- **Why record a dropoff for a "full" passenger:**
  - The cost stays defined, so "all elevators full → choose the cheapest" (A3) has numbers to
    compare.
  - The figure is optimistic, but it is only ever used in that fallback. Normally full elevators are
    excluded before costs are compared.
- **Idle at the pickup floor:** the first stop is the current floor, so the travel time is 0 and the
  doors open at once. This matches D19 and the contract example (pickup 3.10 + 2.0 = 5.10).
- **Check:** E1 idle at 0, R1 0→7 at 3.10. Pickup = 3.10 + 2.0 = 5.100. Dropoff = 5.100 + 1.2 +
  2.5 + 11.417 + 2.0 = 22.217 (SC-003).

## R5. Marginal cost and the decision

- **Decision:**
  - For each candidate, compute `before` = the sum of costs over the model's own timeline, and
    `after` = the same sum over a trial copy with the request inserted (new passenger included). Use
    the same `now` (the request's `time_s`) for both. The marginal cost is `after − before` (A1).
  - On-board passengers keep their real `pickup_time`, so their waiting term is the same before and
    after and cancels.
  - Filter by full-at-pickup when `use_capacity` is on, falling back to all candidates (A3).
  - Then take the minimum. Every candidate within `tie_tolerance` of the minimum ties, and the first
    in config order wins (A4).
- **Diagnostics:** the allocator keeps `last_decision`, a list of `(elevator_id, marginal, full)`
  tuples, for tests and for the scenario recorder (R8). It is not part of any message.
- **Unanswerable request** (no elevator serves both floors): raise `ValueError`. The session from
  feature 001 reports it and sends no reply (spec edge case).

## R6. Copies without the `copy` module

- **Decision:** `ElevatorModel.with_request` builds a new model by hand:
  - a new `LookQueue` from `as_list()` and the direction
  - new `AssignedPassenger` objects copied field by field
  - the same immutable spec and motion model
- **Rationale:** MicroPython's `copy` module is not available in every build. Hand-written copies are
  small and explicit, and they are tested by the "original unchanged" scenario (User Story 2,
  scenario 4).

## R7. Vector file format and runner

- **Decision:** one JSON file per scenario in `tests/vectors/`:

  ```json
  {
    "name": "nearest-basic",
    "description": "E1 at 2 and E2 at 9; request 3->8 goes to E1 (distance 1 vs 6).",
    "algorithm": "nearest",
    "params": {},
    "messages": [ {"seed": 1, "building": {}}, {"elevator_id": "E1"}, {"request_id": "R1"} ],
    "expected": [ {"request_id": "R1", "elevator_id": "E1"} ]
  }
  ```

  `messages` holds only contract messages, and `expected` holds the replies in order.
- **Runner:**
  - `tests/vectors/vector_runner.py` holds a function `run_vector(vector) → list of mismatches`. It
    builds the allocator from `ALGORITHMS[algorithm](**params)`, feeds every message through
    `AlgorithmSession.handle_line(encode(msg))` (exercising the real framing), and compares replies
    in order.
  - `tests/vectors/run_vectors.py` lists the directory, runs every vector, prints `PASS name` or
    `FAIL name: request R7 expected E2 got E1`, and exits non-zero on any failure. It runs on
    MicroPython and CPython.
  - `tests/vectors/test_vectors.py` is a pytest file with one test per vector file, using the same
    `run_vector`.
- **Rationale:** a single comparison function serves both runtimes, and later the ESP32 checks
  (`tests/hardware/run_checks.py`) can send the same `messages` over TCP. MicroPython's `os.listdir`
  and `json` are enough.

## R8. The recorded scenario

- **Decision:** a CPython-only tool, `tests/vectors/record_scenario.py`. It produces a realistic
  message stream without the simulator by **self-simulation**:
  - A seeded `random.Random` draws at least 30 requests over 600 s. The config is the contract
    example extended to 4 elevators (E3 and E4 added, serving all floors), stored in the vector
    itself as its config message.
  - Before each request, it advances each elevator by its own predicted timeline: stops whose
    predicted doors-open time has passed are popped, giving realistic `ElevatorState` messages with
    `floor`, `queue` and `persons`.
  - It runs `SmartAllocator`, records the replies, and checks that no decision is near the tie
    tolerance. A decision is near when the gap between the best and second-best marginal cost is
    between 0.005 and 0.015 (FR-020). If one is, it reports it and the seed is changed.
  - It writes `tests/vectors/recorded-smart-30.json`. A second file records the same messages with
    `NearestAllocator`.
- **Review:** the file is committed once. The tool is re-run only on purpose, and any diff in
  `expected` must be explained in the commit.
- **Alternatives:**
  - Hand-writing 30 states, which is error-prone.
  - Waiting for the simulator feature, which would block T3 for the ESP32.

## R9. CI and local command

- **Decision:**
  - Add `micropython tests/vectors/run_vectors.py` as a second step of the existing `micropython`
    CI job and to `scripts/test_all.sh`.
  - pytest picks up `tests/vectors/test_vectors.py` automatically.
- **Performance check (SC-005):** a pytest test builds 4 elevators with 20 committed passengers each
  and times one `on_request`. It asserts under 50 ms, using the best of 3 runs to avoid noise on
  shared CI machines.
