# Research: Simulator (005)

Decisions taken while planning feature 005. Project-wide decisions are in
[`docs/design/decisions.md`](../../docs/design/decisions.md), mainly D1–D10, D17–D19 and the
new **D20** (simulator gap rules, decided while specifying this feature).

---

## R1. Package layout

- **Decision:** `src/simulator/` with one module per class group from low-level design §2:

  | Module | Contents |
  |---|---|
  | `events.py` | `EventQueue`, the six event classes |
  | `trip.py` | `Trip` |
  | `kinematics.py` | `time_to_cover(motion, distance, x)` (inverse of the D8 profile) and `first_stoppable_floor(...)` |
  | `elevator.py` | `SimElevator` |
  | `links.py` | `AlgorithmLink`, `TcpAlgorithmLink`, `InProcessAlgorithmLink` |
  | `records.py` | `OutputWriter`, `ErrorLog` |
  | `simulation.py` | `Simulation`, `SimulationResult` |
  | `cli.py`, `__main__.py` | the `simulate` command |

- The simulator imports `elevator_core.rules` (motion, LOOK) and `elevator_core.protocol`, and
  **never** `elevator_core.allocation` (D14). A test checks this.

## R2. Event queue and stale events

- **Decision:**
  - `heapq` holding `(time, sequence, event)`, so equal times pop in scheduling order (D19).
  - Motion events (`FloorPass`, `ElevatorArrive`) carry the elevator's **trip token** at
    scheduling time. When a trip is re-targeted (R4), the token is incremented, and events with an
    old token are ignored when popped.
- **Alternative:** removing events from the heap. That is O(n) and error-prone, while the token
  costs one integer comparison.

## R3. SimElevator: handlers return events, effects go to a sink

- **Decision:** every handler returns the list of new events, as in low-level design §2. The other
  effects go to a `sink` object passed to the constructor:
  - `sink.row(event, trip, time, floor)`: writes an output row;
  - `sink.retry(trip, time)`: a passenger who could not board;
  - `sink.state_changed(elevator, time)`: a D9 report.

  `Simulation` is the sink in real runs. Unit tests pass a recorder, so each handler can be tested
  alone.
- **Phases:** `IDLE → MOVING → OPENING → TRANSFER → CLOSING → (MOVING | IDLE)`, as in architecture
  §5.2. A reopen (D20) goes `CLOSING → OPENING` through an arrival at distance 0.

## R4. Joining a trip in progress (D8)

- **First stoppable floor:**
  1. While moving from `A` (departed at `t0`) toward the target `B`, compute the position `p` and
     speed `s` from `MotionModel`.
  2. The stop point is `p ± s²/2a`.
  3. `F` is the first whole floor at or beyond it, in the direction of travel, and never beyond
     `B`.

  New trips are inserted with `LookQueue.insert_trip(src, dst, current_floor=F)`. A pickup between
  `p` and `F` cannot be reached, so the shared LOOK code puts it on a later pass. No special case
  is needed.
- **Re-targeting:** if the queue head becomes a closer floor `C`, the new arrival time is
  `t0 + travel_time(|C − A|)`, the plain rest-to-rest trip from `A` to `C`.
  - **Why this is exact:** from rest at `A`, the trips to `B` and to `C` are identical until the
    `A → C` trip starts braking. `C` passed the can-brake check, so we have not reached that point.
  - Floor passes after `now` are rescheduled with the new token.
- **Floor pass times:** every whole floor strictly between `A` and the target gets a `FloorPass`
  at `t0 + time_to_cover(|f − A|)`, the closed-form inverse of the D8 profile.

## R5. Boarding times (D2)

- **Decision:**
  - When a passenger starts boarding, draw `max(min, mean + std·z)`, where `z` comes from the
    Box–Muller transform on two `rng.random()` values.
  - `rng` is one `random.Random(config["seed"])` for the whole run.
  - With `std = 0` the result is exactly `mean`, which the golden test relies on.
- **Why not `random.gauss`:** as in 003 research R2, only `random()` is guaranteed to be identical
  across Python versions, so `output.csv` stays byte-identical on every machine.

## R6. Capacity and row order

- **Decision:**
  - **At doors open:** the exits are known, so the room is `max_persons − (on board − exits)`.
    The first boarders (in assignment order) up to that room board, and their `PICKUP` rows are
    written now, at the doors-open time. The rest are marked "could not board".
  - **Late joiners (D20):** a passenger who joins during the stop is checked against the remaining
    room when assigned, and their `PICKUP` row is written then.
  - **When the doors start closing:** every "could not board" passenger gets `sink.retry`.
- **Rationale:** every row is written at its own simulation time, so `output.csv` is in time order
  without sorting.

## R7. Algorithm links

- **`TcpAlgorithmLink(host, port, timeout_s=5.0)`:**
  - Setup: connect (with a 5 s connect timeout) and set `TCP_NODELAY`.
  - Messages: `send_config` and `send_state` write one line each. `request(req)` writes the
    request, then reads lines (reassembled with `LineBuffer`) until a `Response` with the same
    `request_id` arrives or the deadline passes. Other lines are ignored (FR-013).
  - Errors: a closed or reset connection marks the link closed, and every later request fails at
    once.
  - Result: `request` returns the reply dict or `None`, with the reason in `last_error`.
  - Latency: the time from sending to receiving the matching reply is recorded with
    `time.perf_counter`.
- **`InProcessAlgorithmLink(allocator)`:** passes every message through `encode` → `decode` →
  `AlgorithmSession`, so tests see exactly the JSON round trip of the TCP path. It is used only in
  tests (FR-018).
- **Validation:** `Simulation` checks each reply with `contract_io.validate_response` (§13 rule 8),
  because it holds the config. An invalid reply counts like a timeout (D10).

## R8. Failures and the abort rule

- **Decision:** `ErrorLog(path)` writes the CSV `request_id,time_s,reason` (D20) and counts
  failures in total and in a row. A success resets the in-a-row counter.
  - The run stops after a failed request if either holds: 10 in a row, or (at least 20 requests
    sent and more than 50% failed).
  - `SimulationResult.aborted` holds the reason. Retries count as requests sent.

## R9. Run summary and CLI

- **Summary (one line each):**

  ```text
  simulated 1227 requests (14 retries), 0 failed, in 2.1 s
  algorithm response time: min 0.3 ms, avg 0.6 ms, max 4.1 ms
  wrote output.csv and errors.log
  ```

- **Exit codes:**
  - 0: the run completed.
  - 1: could not connect, or the run was aborted (the message says which rule).
  - 2: invalid options or input files, checked before connecting.

## R10. Testing approach

- **Unit (pytest):**
  - The event queue, trip IDs and kinematics. `time_to_cover` inverts `position_at`.
  - `SimElevator` scenarios with a recording sink: the golden example, the idle-at-src rule,
    exits before boarding, capacity and retry, direction-aware boarding, joining open doors,
    reopening, the full-at-own-floor rule, joining a trip in progress (can brake / cannot brake),
    floor passes, state fields, and orphan destinations.
- **Simulation with the in-process link:**
  - the golden `output.csv`;
  - byte-identical reruns;
  - every pattern with no lost passenger, ordering and capacity checks (SC-002, SC-005);
  - failure scenarios with fake allocators (invalid elevator, exceptions) and the abort rules.
- **Integration (TCP):**
  - `simulate` against `algo-server` gives exactly the in-process output (SC-003);
  - a server that answers late (with a short `timeout_s`), one that answers wrongly, and one that
    disconnects;
  - the timing of one hour of `up_peak` (SC-004).
- **CLI:** option and input errors, connection refused, and a full run through `main`.
