# Design Decisions – Smart Elevator Allocation System (Ex3)

This document records the decisions made during the planning phase, after reviewing the shared class
contract ([`contracts/CONTRACT.md`](../../contracts/CONTRACT.md)).
Every decision here **complies with the contract and does not change it**.

---

## Guiding Principles

| # | Principle | Explanation |
|---|---|---|
| P1 | **The contract is fixed** | Per the lecturer, the contract cannot be changed: no new fields, columns or keys. Any solution that requires a contract change is rejected. |
| P2 | **Any algorithm runs on our simulator** | Any contract-compliant algorithm, including other teams', must run on our simulator without modification. |
| P3 | **The algorithm is a separate program** | The algorithm talks to the simulator over the network using contract JSON messages. Our Python algorithm, the ESP32 and other teams' algorithms all connect the same way. |
| P4 | **The simulator has no settings of its own** | The simulator's only inputs are `config.json` + `requests.csv`. No hidden settings, so anyone who brings contract-compliant files gets exactly the same behavior. |

### System flow

```
config.json + generator parameters ──► Generator ──► requests.csv
config.json + requests.csv ──► Simulator ◄──network (JSON)──► Algorithm (Python / ESP32 / other team)
                                   │
                                   ▼
                    output.csv + errors.log + metrics
```

---

## Decisions

### D1 – Stop ordering
- **Problem:** `Response` returns only `elevator_id`. The contract does not say who decides the order in which an elevator stops.
- **Decision:**
  - **All choices are made by the algorithm.** Its choice is **which elevator** serves each request, sent in the standard `Response`.
  - **The simulator makes no decisions.** It represents the physical elevators: it carries out the algorithm's instructions and operates each elevator by fixed, documented rules, the same way it applies the motion and door formulas.
  - One of these fixed rules is the **stop-ordering rule (LOOK)**: the elevator keeps moving in its current direction until there are no more stops in that direction, then reverses. A new request's `src` and `dst` are inserted into the assigned elevator's queue by this rule. Like a real elevator controller, the rule is built in, known in advance, and never changes.
  - **Pickups are direction-aware:** a passenger is picked up only on a pass in their own direction of travel. Example: an elevator at floor 4 going up with queue `[7, 10]` gets a trip 8 → 2. The queue becomes `[7, 10, 8, 2]`, not `[7, 8, 10, 2]`: nobody boards a car going the wrong way, as in a real elevator with direction lanterns. The passenger's arrival time is about the same, and they do not occupy a place in the car on the upward leg. (Decided while specifying feature 001.)
  - **Turning-point pickups are kept:** a pickup at the point where the elevator turns (for example a down passenger at floor 10, the top of the up pass) would be lost when a later trip extends that pass beyond 10. So after every insertion, each waiting passenger is checked, and one whose pickup is no longer on a pass in their direction is inserted again (`LookQueue.serves` / `repair`). The simulator and the algorithm use the same code. (Found and fixed while implementing feature 005: without it a passenger could wait forever. The recorded vectors were re-recorded.)
  - The algorithm knows the rule, so it keeps an exact **prediction** of each elevator's queue (contract §10: "updates its internal queues") and can compute the outcome of each possible assignment before choosing.
  - When an `ElevatorState` arrives, the algorithm replaces its prediction with the reported state (contract §8: "correct its model").
- **Why:** `Response` contains only `request_id` and `elevator_id`, and fields cannot be added (P1). There is no channel to send a stop order, so the order must be a fixed rule that everyone knows. The algorithm still controls the outcome through its choice of elevator.

### D2 – Boarding and exit time
- **Problem:** if values are drawn in boarding order, an algorithm that changes the order also changes the times passengers get.
- **Decision:** boarding time is drawn **at the moment of boarding**, from a single random generator seeded with `seed`, using the elevator's `mean`, `std` and `min`. If the drawn value is below `min`, `min` is used. The value is stored with the request and reused for the exit.
- **Why:** the standard deviation is small (about 0.3 s) compared with trip times of tens of seconds, and with many requests the noise averages out. The effect on aggregate metrics is negligible.

### D3 – Request generator
- **Decision:**
  - **No `traffic.json`.** All scenario settings are generator command-line parameters.
  - Input: `config.json` (per the contract) plus parameters:

    | Parameter | Required | Default | Description |
    |---|---|---|---|
    | `--config` | ✓ | | Building file per the contract |
    | `--duration` | | 3600 | How long to generate requests, in seconds |
    | `--pattern` | | Based on `building_type` | `up_peak` / `down_peak` / `lunch` / `interfloor` |
    | `--rate` | | Derived from `occupants` and the pattern | Requests per minute (manual override) |
    | `--out` | | `requests.csv` | Output file |

  - **Arrivals are random (Poisson process):** on average `rate` requests per minute, with exponentially distributed gaps, so requests sometimes come in bursts, as people arrive independently.
  - **Traffic patterns** (named by direction, since "morning" means up in an office and down in a residential building):

    | Pattern | Situation | Trip mix |
    |---|---|---|
    | `up_peak` | Everyone arrives | ~85% lobby → upper floor, ~10% inter-floor, ~5% → lobby |
    | `down_peak` | Everyone leaves | ~85% → lobby, ~10% inter-floor, ~5% lobby → upper floor |
    | `lunch` | Two-way | ~40% → lobby, ~40% lobby → upper floor, ~20% inter-floor |
    | `interfloor` | Normal daytime | Random `src` and `dst` |

  - **Default pattern:** `office` → `up_peak`, `residential` → `down_peak`, `hotel` / `hospital` / `mixed` (or no metadata) → `interfloor`.
  - **Default rate:** peak handling rule of thumb, 12% of `occupants` in 5 minutes (900 occupants → about 22 requests/min) for `up_peak` / `down_peak`, half of that for `lunch`, a quarter for `interfloor`. Without `occupants`: 10 requests/min.
  - **The rate is constant for the whole duration**, and the number of requests is not capped by `occupants`: a resident can use the elevator more than once (going out and coming back). Example: 900 occupants, `up_peak`, 3,600 s → about 1,300 requests. For a realistic 5-minute peak, run with `--duration 300`. (Decided while specifying feature 003.)
  - **Rules:** `src ≠ dst`, and at least one elevator serves both (contract §13 rule 6). Lobby = `lobby_floor`, else floor 0, else the lowest floor. Output sorted by `time_s`, then `request_id` (contract §11).

  - The seed is read from `config.json`, not from a separate parameter.
  - Every run has a **finite duration**, so two algorithms receive exactly the same list of requests.
  - An endless demo mode for the GUI is a future option, for display only.
- **Why:** the contract defines only the generator's input (the config) and output (`requests.csv`). How it produces requests is open, so that is where scenario settings belong.

### D4 – Full elevator
- **Problem:** per contract §9, a passenger whose elevator arrives full sends a new request with a new ID. Their first wait is lost.
- **Decision:** a retry gets an ID of the form `R5-2`, then `R5-3`, and so on. The contract only requires a unique string, so this is valid.
  - The analysis tool links the attempts. The passenger's real total time = `DROPOFF` of the last attempt − `ASSIGN` of the original request.
  - New metric: **number of full arrivals**.

### D5 – Capacity
- **Decision:** capacity is checked by `max_persons` only. There is no random passenger weight.
  - `load_kg` (optional in `ElevatorState`) is reported as an estimate: `persons × (max_weight_kg / max_persons)`.
- **Why:** a random weight would require a setting outside the contract, which violates P4. In practice the person limit almost always binds first (13 × 75 = 975 < 1000), and in class `max_persons` was defined as "how many people are allowed on average". The `load_kg` formula is not a setting: it uses contract data only.

### D6 – When a passenger is "picked up" and "dropped off"
- **Decision:** `PICKUP` and `DROPOFF` are the moment the doors are **fully open** (stop + `door_open_s`).
- **Verified against the contract example (§12):**

  | Step | Time |
  |---|---|
  | ASSIGN (E1 idle at floor 0) | 3.10 |
  | + `door_open_s` (2.0) → PICKUP | 5.10 ✓ |
  | + boarding (≈ 1.20) + `door_close_s` (2.5) | 8.80 |
  | + 7-floor trip (trapezoid, 11.42) | 20.22 |
  | + `door_open_s` (2.0) → DROPOFF | 22.22 ✓ |

- This example will be an **automated test** of the simulator. The test runs it with `std = 0` (boarding exactly 1.2 s) so it is deterministic, and expects `PICKUP` 5.100 and `DROPOFF` 22.217 within 0.001 (D18). The contract's 22.22 is the same value rounded to 2 decimals.

### D7 – What happens at a stop
1. Doors open (`door_open_s`).
2. **Exiting passengers first**, one after another. Times add up.
3. **Then boarding passengers**, one after another, while there is room (`max_persons`).
4. Anyone who could not board gets a retry (D4).
5. Doors close (`door_close_s`) and the elevator continues.

### D8 – Motion model
- **Decision:**
  - **Long trip (trapezoid):** accelerate → constant top speed → decelerate.
  - **Short trip (triangle):** when the distance is shorter than `v²/a`, the elevator never reaches top speed. It accelerates to the midpoint and then decelerates.
  - Trip time for distance `d` (in floors), with `v` = `max_speed_floors_per_s` and `a` = `acceleration_floors_per_s2`:
    - if `d ≥ v²/a`: `t = d/v + v/a`
    - otherwise: `t = 2·√(d/a)`
  - **Adding a stop while moving:** allowed only if there is enough distance to brake (`v_now²/(2a)`). Otherwise the stop is deferred to the next pass.

### D9 – State reports (`ElevatorState`)
- **Decision:** the simulator sends a report:
  - **On every change:** stopping, passing a floor, or a queue change.
  - **Before every `Request`:** a full report of all elevators, so the algorithm has an up-to-date picture at decision time.
- **Direction of travel** is not in the contract, so it is inferred: `queue[0] > floor` = going up, `queue[0] < floor` = going down, empty `queue` = idle.

### D10 – Network latency and failures
- **Decision:**
  - **The simulation clock pauses** while waiting for the algorithm's response. This matches the contract: `ASSIGN` time = request time.
  - **Real response time** (in milliseconds) is measured and reported.
  - **5-second timeout:** if there is no response, the request is written to `errors.log` (ID, time, reason) and counted as a "failed request". The simulation **continues** with the next request.
  - An **invalid response** (unknown `elevator_id`, or an elevator that does not serve both `src` and `dst`, contract §13 rule 8) is handled exactly like a timeout.
  - A failed request is not written to `output.csv`, because `elevator_id` is required there.
  - **Abort when the algorithm is clearly broken.** The simulation stops with a clear error message if either holds:
    - **10 consecutive failed requests** (e.g. the ESP32 disconnected; detected within about 50 s), or
    - **more than 50% of requests failed**, after at least 20 requests.

    Everything already written to `output.csv` and `errors.log` is kept. These thresholds, like the 5 s timeout, are fixed constants in code, not settings (P4).
- **Why:** we compare the **quality of the algorithm's decisions**, not network speed, and a failure on one request does not bring down the whole run. But a run where most requests fail has no meaning, so it stops instead of wasting time.

### D11 – Language: Python everywhere
- **Problem:** the algorithm must run both on the PC (for fast simulation runs and tests) and on the ESP32 (assignment item 11). Two implementations in two languages (e.g. Python + C++) can silently drift apart.
- **Decision:**
  - The simulator, generator, GUI and PC algorithm are written in **Python** (CPython).
  - The ESP32 runs **MicroPython**.
  - The allocation logic is **one shared core module** that runs unchanged on both. It uses only the Python subset that MicroPython supports: no third-party libraries (e.g. no `numpy`), no `dataclasses`, and no runtime dependency on `typing`.
  - Only a thin **platform layer** differs between PC and ESP32: WiFi connection and socket setup.
  - The shared test vectors run on CPython and on MicroPython (the MicroPython Unix port can run them on the PC, without the board).
- **Why:** one codebase makes "same behavior on PC and ESP32" nearly automatic. The allocation computation is small (a few elevators, tens of stops), well within MicroPython's speed and memory.
- **Confirmed:** the lecturer left the board's language open, so MicroPython is our choice (feature 008).

---

## Phase 2 Decisions (High-Level Design)

See [`architecture.md`](architecture.md) for how these fit together.

### D12 – ESP32 link: WiFi, ESP32 as access point
- **Decision:** the ESP32 connects over **WiFi**, not BLE. The ESP32 **always creates its own WiFi network** (access point mode) and the PC connects to it directly.
  - Network name `Elevator-ESP32`, fixed simple password `elevator123` (not a secret, kept in code so strangers don't join by accident).
  - Fixed address: `192.168.4.1`, port 5000. The simulator always runs with `--algo 192.168.4.1:5000`.
  - No `wifi_config` file and no credentials to manage.
  - `main.py` starts automatically on power-up. The on-board LED **blinks** when ready and **stays on** while the simulator is connected (on a color LED: red blinking when ready, blue blinking with a PC on the WiFi, green during a run and blinking green for 3 s after it; D23, D25).
- **Demo steps:** power the ESP32 (USB or power bank) → wait for the LED → connect the PC to `Elevator-ESP32` → run the simulator. One-time setup beforehand: flash MicroPython and upload the code.
- **Why WiFi:** the simulator connects to the ESP32 exactly like it connects to the PC algorithm, only the address differs (P3). BLE would need separate connection code and splitting messages into small packets (about 20–240 bytes), since an `ElevatorState` with a long queue may not fit.
- **Why access point mode:** zero configuration and independent of the venue's network (no blocked device-to-device traffic, no passwords). It is still WiFi, which satisfies assignment item 11. The only cost: the PC has no internet while connected, which does not matter in a demo.

### D13 – Network protocol
- **Transport:** TCP, one JSON message per line (newline-terminated).
- **Roles:** the algorithm is the **server** (listens on a host and port). The simulator is the **client** and is given the address: `--algo host:port`.
- **Message identification by shape**, since a `"type"` field cannot be added (P1):

  | If the message has... | It is |
  |---|---|
  | `building` | config (`SimulationConfig`) |
  | `src` | `Request` |
  | `queue` | `ElevatorState` |

  Messages on the wire are exactly the contract messages, with no envelope. Another team only needs to know "TCP, one JSON per line".
- **Session:** connect → config (once, contract §4) → `ElevatorState` for all elevators before each `Request` (D9) → `Request` → wait for `Response` (clock paused, D10) → `ElevatorState` on every change → … → close.
- Only a `Request` gets a reply. The config and `ElevatorState` messages do not.

### D14 – Folder structure
```
contracts/            class contract, unchanged
docs/design/          decisions, architecture, later class diagrams
specs/                Spec Kit feature specs
src/
  elevator_core/      ★ shared by PC and ESP32, MicroPython-compatible
    rules             motion formula, LOOK stop ordering
    allocation        smart algorithm + baseline
    protocol          message identification, JSON line encode/decode
  contract_io/        PC: config and CSV read/write, contract §13 checks
  generator/          PC: request generator
  simulator/          PC: event engine, elevators, algorithm link, output
  algo_server/        PC: TCP server wrapping elevator_core
  analysis/           PC: metrics and charts from output.csv
  gui/                PC: replay viewer
firmware/esp32/       MicroPython: WiFi + TCP server wrapping elevator_core
tests/
  vectors/            ★ shared test vectors, run on CPython and MicroPython
scenarios/            example configs and request files
```
- The simulator uses only `elevator_core.rules` and `elevator_core.protocol`. It never imports `allocation`: it meets the algorithm only over the network, like any other team's algorithm (P2).
- `algo_server` and `firmware/esp32` are two thin wrappers around the same core. They differ only in networking.

### D15 – GUI: replay from files
- **Decision:** the GUI replays a finished run from `config.json` + `output.csv`, like a video: play, pause, speed control, seek, and two runs side by side (e.g. smart vs baseline).
- **Positions between stops** are reconstructed exactly from the motion model (D8): arrival time at a stop = event time − `door_open_s`, and departure from the previous stop = arrival − computed trip time.
- **Why:** the GUI stays fully separate and reads contract files only, as in the contract's flow diagram. It can replay any team's `output.csv`.
- **Future: live view.** A live mode during a running simulation is planned for later (e.g. for the ESP32 demo). The GUI reads events from an abstract **event source**: today a file source, later a live simulator source, with no change to the drawing code.
  Built in feature 013: see D25 for how it works.

### D16 – GUI technology
- **Decision:** **pygame** for the replay animation, **matplotlib** for metric charts (produced by the analysis component, also used in the final report).
- **Why:** pygame is built for smooth 2D animation and keyboard and mouse control, and stays in Python. tkinter animates poorly, matplotlib is weak at interactive animation, and a web UI would add a second language.
- **Package:** the code uses `import pygame`, installed from **pygame-ce**, the community edition with the same API. The original pygame has no ready-made build for the Python version used for development (3.15), and pygame-ce does. (Decided with the user while specifying feature 007.)

### D17 – Simulation engine: discrete-event
- **Decision:** the simulator is **discrete-event**. It keeps a time-ordered queue of future events and jumps directly from one event to the next. Handling an event computes when the next ones happen and schedules them (e.g. "doors fully open at 5.10 → boarding done at 6.30").
- **Why:**
  - **Exact times.** Times come straight from the motion and door formulas, so the contract example (`DROPOFF` 22.217, shown as 22.22 in the contract) matches exactly. A fixed time step of 0.1 s would detect the arrival at 20.3 instead of 20.2167, and errors would accumulate at every stop.
  - **Faithful to the continuous model.** Since motion has a closed-form solution (D8), there is no need to sample it.
  - **Matches a real elevator controller**, which reacts to sensor events (floor sensor, door switch, button) rather than polling.
  - **Fits earlier decisions:** pausing the clock for the algorithm (D10) means not advancing to the next event until the `Response` arrives, and floor-pass reports (D9) are one more event type.
  - **Efficient:** work is done only when something happens.
- The GUI still animates smoothly, because it computes positions at any moment from the formulas (D15).

---

## Phase 3 Decisions (Low-Level Design)

See [`allocation-method.md`](allocation-method.md) and [`low-level-design.md`](low-level-design.md).

### D18 – Time precision
- **Decision:** times in files are written with **3 decimals** (resolution 0.001 s). Tests treat two times as equal when they differ by less than **0.001**. Inside the simulator, computation keeps full precision.
- **Why:** 0.001 s is far below anything meaningful for elevators. The contract fixes the decimal point but not the number of decimals.

### D19 – Simulator details
- **`Trip`** is the simulator's internal class for one request while it is handled (state, assigned elevator, drawn boarding time, retry link). It is internal, so it is not governed by the contract, which covers only data passed between components.
- **Same-time events** are handled in the order they were scheduled, so a run is always reproducible.
- **An idle elevator already at the pickup floor** opens its doors immediately (as in the contract example: `ASSIGN` 3.10 → `PICKUP` 5.10).
- **A passenger arriving while their assigned elevator stands at the floor with doors open** boards immediately.
- The number of elevators is the length of `building.elevators` in the config. One `SimElevator` (and one algorithm `ElevatorModel`) is built per entry.

### D20 – Simulator gap rules
Decided while specifying feature 005. Each rule fills a gap the earlier decisions left open. Each
one also matches what the algorithm's own prediction (feature 002) already assumes, so the simulator
still makes no decisions (D1).
- **When a stop leaves the queue:** the floor the elevator is serving stays first in the reported
  `queue` while the doors open and passengers move. It is removed when the doors **start closing**,
  and that state report already carries the final `persons`. The algorithm reads "stop left the
  queue" as "its exits and boardings are done" (002 research R3).
- **Retry time:** a passenger who could not board (D4) sends the retry when the doors start
  closing.
- **Joining open doors:** a passenger assigned while their elevator stands at their floor with the
  doors open (or opening), and who will leave in their direction, boards in this stop (D19). Their
  `PICKUP` time is the assignment time if the doors were already open, so `PICKUP` is never
  before `ASSIGN`.
- **Doors closing:** a pickup assigned at the floor while the doors are closing makes the doors
  reopen after they close, with a full door cycle (travel distance 0).
- **Full elevator at its own floor:** if the elevator is full while its doors are closing, a new
  pickup at that floor is not served in this stop. It goes on a later pass. Otherwise an algorithm
  that ignores capacity (the baseline, A5) could keep the elevator reopening at the same floor
  forever.
- **Orphan destination:** when a passenger cannot board, their destination stays in that
  elevator's queue, and the elevator still stops there. Stops are registered when the request is
  assigned (destination dispatch), and every algorithm predicts the visit.
- **Floor passes:** a moving elevator reports every floor it passes, including floors it does not
  serve.
- **`errors.log`:** CSV with header `request_id,time_s,reason`, one row per failed request (D10).

### D21 – Analysis and run-checker gap rules
Decided while specifying feature 006. The metrics (see [Metrics](#metrics)) and the nine
invariants (T2) leave these points open:
- **One passenger = one journey:** the attempts `R5`, `R5-2`, `R5-3`, … are linked by their IDs
  (D4). Total time = last `DROPOFF` − first `ASSIGN`. Waiting time = last `PICKUP` − first
  `ASSIGN`, so time lost to a full elevator counts as waiting. Travel time = last `DROPOFF` − last
  `PICKUP`.
- **Undelivered passengers:** a journey with no `DROPOFF` (the last attempt failed, or the run
  was aborted) is counted separately. It is left out of the time statistics, never counted as 0.
- **Statistics:** average, 95th percentile (nearest rank) and maximum. The maximum alone depends on
  one passenger, and the average hides the unlucky ones.
- **Algorithm response time** is not in the files, so `simulate` reports it (feature 005) and
  `analyze` does not.
- **Run checker (`check-run`):**
  - Rule 8 (reproducible) needs two runs, so it cannot be checked from one set of files. The
    randomized test suite checks it, and `check-run` reports it as not checked.
  - Rows whose ID is neither a request nor a retry named by D4 (`<id>-<n>`) are reported as
    **warnings**, not violations, because another team may name retries differently (the contract
    only requires a new ID).
  - Times in the files have 3 decimals, so time comparisons allow 0.002 s of rounding.
  - Capacity is replayed per stop: at one elevator and one time, drop-offs are applied before
    pickups, whatever the row order.
  - `ASSIGN` rows say which elevator was chosen, not where it is, so rules 6 and 7 use only
    `PICKUP` and `DROPOFF` rows.

### D22 – Replay gap rules
Decided while specifying feature 007. D15 says how positions between stops are rebuilt. These
points were open:
- **A stop** is one or more `PICKUP` / `DROPOFF` time groups of one elevator in a row at the same
  floor (a passenger joining open doors adds a later group, D20). The doors are fully open at the
  first group's time. The elevator arrived `door_open_s` earlier and leaves for the next stop at
  "next arrival − trip time" (D15).
- **Before its first stop** an elevator starts from its `initial_floor`.
- **Stops without rows** (an orphan destination, D20) are not in the file, so the replay draws the
  car going straight to the next visible stop. The times of the visible stops are still exact.
- **Waiting passengers:** a passenger waits at `src` from the first `ASSIGN` to the last `PICKUP`,
  retries included (D4, D21). One who was never picked up waits until the end.
- **Duration:** the last event time + 5 s. In a comparison both runs share one clock, and the
  duration is the longer one.
- **Safety:** if a file is not physically possible (a trip shorter than the motion model allows),
  the trip is drawn starting at the previous stop's departure instead of moving backwards in time.

### D23 – Firmware gap rules
Decided while specifying feature 008. D11 and D12 say what runs on the board and how it connects.
These points were open:
- **Algorithm on the board:** smart with default settings. It is one setting in
  `firmware/esp32/settings.py`. The protocol has no message to choose an algorithm (P1).
- **Connections:** one at a time, with a new allocator for each, like `algo-server`. A second
  simulator waits until the first one ends.
- **The server loop is platform-neutral** (`firmware/esp32/server.py`). It also runs on the PC
  (MicroPython Unix port and CPython), so a full simulation against the real firmware code is
  tested in CI. Only the access point and the LED (`board.py`) are board-only.
- **Memory:** a garbage collection every 20 requests, and the free memory printed over USB every
  100 requests.
- **Check 3 (vectors over WiFi)** sends only the vectors for the board's algorithm with default
  settings. The others are reported as skipped.
- **Check 4** compares the board's run with an in-process run of the same allocator, which uses the
  same JSON round trip as `algo-server`, so no second server is needed.
- **MicroPython version:** the board is flashed with 1.29, the development version. The code
  still supports every version tested, 1.26 (CI) to 1.29: before 1.27 sockets have no `sendall`, so
  replies fall back to a `send` loop. The board prints its version as the first log line, and the
  Results Log has a column for it.
- **The board (feature 012):** the course's board turned out to be an ESP32-S3 (ESP32-S3FH4R2:
  4 MB flash, 2 MB PSRAM, native USB), not a classic ESP32. The code needed no change. The image is
  `ESP32_GENERIC_S3`, written at address `0`. Its LED is a WS2812 color LED on pin 21 that takes red
  before green, so `board.Led` supports color LEDs (`LED_RGB`, `LED_SWAP_RG`), and `settings.py`
  defaults to this board. A classic DevKit's plain LED on pin 2 is still supported.

### D24 – What-if experiments beyond the contract
Decided with the user while asking whether the algorithm could do better (feature 011).
- **Prefer restricted** is an option of the smart algorithm (`prefer_restricted_s`, off by
  default). Among the elevators within that many seconds of the cheapest, the one serving the
  fewest floors is chosen, which keeps the flexible elevator free. It fits the contract, so it also
  runs on `algo-server` and the ESP32.
- **Reassignment before pickup** and **moving empty elevators** need messages the contract does
  not have, and the contract cannot change. They exist only in `src/whatif/`, an in-process
  experiment used by `scripts/experiments.py`. They are never part of the simulator's normal
  path, the algorithm server or the firmware.
- **What-if output** is still a valid contract `output.csv`: each `ASSIGN` row names the elevator
  that finally served the passenger, at the original time.

### D25 – Live view
Asked by the user once the board worked: our own GUI of what happens live on the ESP32
(feature 013). The user chose a live building view plus an ESP panel.
- **`live` is `simulate` paced by a clock** (simulated time = wall time × speed). Pacing changes no
  result: the files are byte-identical to `simulate`'s, which is tested against the firmware code.
- **The clock holds while the algorithm decides**, as the simulator's clock does, so a slow reply
  shows as a short freeze, not as a jump.
- **The building is the replay's drawing**, fed by the running simulation's state instead of a
  finished file. A stop where nobody boards shows live, though the replay cannot see it.
- **The panel** lists every decision: request, chosen elevator or failure reason, and response
  time; plus the state, counts and a chart of recent response times.
- **No seeking:** a live run cannot jump ahead. Use `replay` on its files afterwards.
- **The board's LED shows the same states** (asked by the user on the board): red blinking when
  ready, blue blinking when a PC is on its WiFi, green during a run, green blinking for 3 s after
  it. A plain LED keeps the old blink / steady on.

---

### D26 – Learning the demand (optional, off by default)
Added after review: the assignment's traffic-algorithms feature speaks of analyzing passenger
patterns, and the smart algorithm only reacted to the current state.
- **What is learned:** the share of each source floor among the requests of the last 5 minutes. It
  uses only `Request` messages, so the contract does not change. A retry (D4) is a request too, so
  it counts again.
- **How it is used:** for each candidate the algorithm computes how long the next request would
  wait, on average over those floors, until some elevator could get there after finishing its
  queue. `learn_weight` times the change in that wait is added to the marginal cost (A1).
- **Why not park idle elevators:** the contract has no message for it (D24), so what is learned
  can only affect which elevator gets a request.
- **Off by default** (`learn_weight` = 0), turned on with `algo-server --learn`: the measured gain is
  small and depends on the building and load. The weights were compared on the same 10 seeds used
  to judge them ([conclusions §6](../conclusions.md#6-can-the-algorithm-do-better)).
- **Checked again after review** ([table](../results/learning-check.md)): on other seeds and with
  traffic that changes during the run, a control that takes every floor as equally busy gains about
  as much. So most of the gain is from keeping an elevator free, not from learning, and the option
  stays off. It was not run on the board; a recorded vector checks it on MicroPython.

---

## Phase 4 Decisions (Testing Strategy)

See [`testing-strategy.md`](testing-strategy.md) and [`../testing/hardware-checklist.md`](../testing/hardware-checklist.md).

### T1 – Test-driven development
For the elevator core and the simulator, tests are written before the code (write a failing test from the design, then the minimal code that passes it). The design documents already hold the expected answers. For the GUI, `ReplayTimeline` calculations are tested and the drawing is checked visually. Tool: `pytest`.

### T2 – Invariants on random runs
Nine rules checked from the files alone after many randomized runs: no lost passenger, time order, right floors, same elevator, capacity, no teleporting, one place at a time, reproducibility, format. The checker is also a standalone CLI (`check-run`) that can validate any team's output.

### T3 – Shared vectors
Fixed scenarios of contract messages in → expected `Response`s out, as JSON. Two kinds: hand-verified (correctness) and recorded (PC/ESP32 consistency and regression). They run on CPython (`pytest`), on MicroPython's Unix port on the PC, and on the real ESP32 over WiFi. No vector sits near the 0.01 tie tolerance (A4).

### T4 – Continuous integration
GitHub Actions runs `pytest` (invariants on a few seeds) and the MicroPython vectors on every push to every branch, on every pull request to `main` (testing the merge result), and manually. Hardware tests and GUI visuals are not run in CI.

### T5 – Hardware checklist
Eight checks on the real ESP32 before demos and after code uploads: boot, network, vectors over WiFi, a full run whose `output.csv` must be identical to the PC run, response time (average < 300 ms, max < 2 s), disconnect mid-run, reconnect, and a long run (one simulated hour of `up_peak`, about 7,000 requests with the example building) with stable free memory. Checks 3, 4, 5 and 8 are automated by `tests/hardware/run_checks.py`.

---

## Algorithm Requirements and Decisions

- **R1 – Priority for the longest-waiting passengers:** the algorithm must give extra weight to passengers who have been waiting a long time, so no one gets "stuck". → Solved by A2.
- **R2 – Baseline for comparison:** we also implement a simple algorithm to compare the smart algorithm against. → Solved by A5 and A6.

### A1 – Choose by marginal cost
For each candidate elevator, compute how much the **total cost of all passengers** grows if the new request is added: the new passenger's cost plus the delay caused to passengers already assigned to that elevator. Choose the elevator with the lowest marginal cost. This directly targets the objective: the sum of all passengers' times, not only the new one's.

### A2 – Gradual priority for long waits
Each passenger's cost is `total time + wait² / 1200`. The longer someone has waited, the more each extra second of waiting costs. After 10 minutes of waiting an extra second costs double. The constant (`wait_scale`, 1200) is a parameter of the algorithm. Priority acts through the choice of elevator: the algorithm avoids elevators where the new passenger would delay someone who has already waited long.

**Changed after review:** the constant was 120. Under heavy load that priority was too strong: almost
everyone has waited long, so new passengers were sent to worse elevators to spare others a few
seconds, and everyone waited longer. We compared 120, 300, 600, 1200 and no priority, on the
experiments' 10 seeds and on 20 new ones, and chose 1200 after seeing both. On the new seeds
([table](../results/smart-variants.md)), against 120:
- the office at 27 and 33 requests /min improves by 8% and 14% on average, in all 20 seeds;
- the example building's `down_peak` gets 1.4% worse, and the residential block at 9 /min 1.6% worse;
- the other loads change by +0.3% to −3.4%.

At 33 /min no priority at all is slightly better still (16%). We keep the weak priority because R1
asks for it: it still decides when the costs are close and someone has waited minutes
([example](allocation-method.md#3-worked-example)).

### A3 – Price the passengers a full elevator leaves behind
A passenger who finds the elevator full keeps waiting, as if it had not come (D4). So the algorithm
costs them as served by a trip back: the elevator finishes its queue, returns to `src`, and only then
takes them to `dst`. This covers the new passenger, and also someone already waiting whose last
place the new passenger would take. The algorithm counts passengers itself and corrects with `persons` from `ElevatorState` when present (it is optional in the contract).

It is an estimate: in reality the passenger requests again and may get another elevator, and the
elevator may collect new stops before it returns.

**Changed after review:** the first rule excluded an elevator predicted full at the new passenger's
floor while another had room, but costed everyone left behind as if they had got in. The rule is
gone (`exclude_full` brings it back for experiments): a full elevator is now expensive by itself, and
may still be chosen when the alternative is worse. On 20 seeds the experiments do not use
([table](../results/smart-variants.md)), against the old rule:
- the example building's `down_peak` improves by 9%, its `up_peak` by 2% to 3% when overloaded, and
  the office at 33 /min by 7%;
- the residential block gets 2% worse at 12 /min and 5% to 6% worse at 15 /min;
- normal loads hardly change;
- **more passengers meet a full elevator at some loads,** because it may now be chosen: 109 instead
  of 92 per run in the office at 33 /min, 18 instead of 11 and 115 instead of 94 in the residential
  block at 12 and 15 /min. In the office they still arrive sooner on average; in the residential
  block they do not. In the example's `down_peak` it is fewer: 147 instead of 175.

Keeping both the price and the rule was worse than the price alone at every overloaded load. In the
two buildings with two elevators, ignoring capacity altogether does about as well or better; the
price pays off in the office, where at 33 /min there are 40% fewer full arrivals than when capacity
is ignored.

### A4 – Ties and precision
Costs that differ by less than 0.01 are treated as equal, and ties go to the elevator listed first in the config. This keeps the PC (about 16 significant digits) and the ESP32 (MicroPython floats, about 7 digits) on the same decision.

### A5 – Baseline: nearest elevator
The baseline picks the elevator closest to `src` in floors, among those serving both `src` and `dst`. Ties go by config order. It does not check capacity or delays to others, so the comparison shows what the smart algorithm adds. For experiments, the smart algorithm also has switches (`use_priority`, `use_capacity`, `exclude_full`) to measure each part's contribution.

### A6 – Stronger baseline: nearest elevator in the right direction
Added after review: A5 ignores travel direction, so beating it says little. `nearest-direction`
first keeps the elevators that are idle, or heading toward `src` in the passenger's direction, and
takes the closest of them (ties by config order). If there is none, it takes the closest of all,
as A5 does. A moving elevator's floor is the last one it passed (D9), so one that has just left
`src` still counts as heading toward it. It still ignores capacity and delays to others. A5 stays, to show what direction alone
adds.

---

## Metrics

| Metric | Calculation |
|---|---|
| **Total time** (primary metric) | `DROPOFF − ASSIGN`, average and maximum (retries linked, D4) |
| Waiting time | `PICKUP − ASSIGN` |
| Travel time | `DROPOFF − PICKUP` |
| Full arrivals | Number of retries (D4) |
| Failed requests | Number of timeouts and invalid responses (D10) |
| Algorithm response time | Milliseconds (D10), important for the ESP32 |

---

## Future Work
- ~~**Live GUI view** during a running simulation (D15).~~ Done in feature 013 (D25).
- **Endless demo mode** for the generator, for display only (D3).
