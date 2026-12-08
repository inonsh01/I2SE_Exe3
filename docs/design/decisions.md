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
    | `--scenario` | | Based on `building_type` | `morning` / `lunch` / `evening` / `mixed` |
    | `--rate` | | Derived from `occupants` and the scenario | Requests per minute (manual override) |
    | `--out` | | `requests.csv` | Output file |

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

- This example will be an **automated test** of the simulator.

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
  - A failed request is not written to `output.csv`, because `elevator_id` is required there.
- **Why:** we compare the **quality of the algorithm's decisions**, not network speed, and a failure on one request does not bring down the whole run.

### D11 – Language: Python everywhere
- **Problem:** the algorithm must run both on the PC (for fast simulation runs and tests) and on the ESP32 (assignment item 11). Two implementations in two languages (e.g. Python + C++) can silently drift apart.
- **Decision:**
  - The simulator, generator, GUI and PC algorithm are written in **Python** (CPython).
  - The ESP32 runs **MicroPython**.
  - The allocation logic is **one shared core module** that runs unchanged on both. It uses only the Python subset that MicroPython supports: no third-party libraries (e.g. no `numpy`), no `dataclasses`, and no runtime dependency on `typing`.
  - Only a thin **platform layer** differs between PC and ESP32: WiFi connection and socket setup.
  - The shared test vectors run on CPython and on MicroPython (the MicroPython Unix port can run them on the PC, without the board).
- **Why:** one codebase makes "same behavior on PC and ESP32" nearly automatic. The allocation computation is small (a few elevators, tens of stops), well within MicroPython's speed and memory.
- **To confirm:** that the course accepts MicroPython on the ESP32.

---

## Phase 2 Decisions (High-Level Design)

See [`architecture.md`](architecture.md) for how these fit together.

### D12 – ESP32 link: WiFi
- **Decision:** the ESP32 connects over **WiFi**, not BLE.
- **Why:** with WiFi the simulator connects to the ESP32 exactly like it connects to the PC algorithm, only the address differs (P3). BLE would need separate connection code and splitting messages into small packets (about 20–240 bytes), since an `ElevatorState` with a long queue may not fit.
- **If the university network blocks device-to-device traffic:** use a phone hotspot, or have the ESP32 run its own access point and connect the PC to it.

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

### D16 – GUI technology
- **Decision:** **pygame** for the replay animation, **matplotlib** for metric charts (produced by the analysis component, also used in the final report).
- **Why:** pygame is built for smooth 2D animation and keyboard and mouse control, and stays in Python. tkinter animates poorly, matplotlib is weak at interactive animation, and a web UI would add a second language.

### D17 – Simulation engine: discrete-event
- **Decision:** the simulator is **discrete-event**. It keeps a time-ordered queue of future events and jumps directly from one event to the next. Handling an event computes when the next ones happen and schedules them (e.g. "doors fully open at 5.10 → boarding done at 6.30").
- **Why:**
  - **Exact times.** Times come straight from the motion and door formulas, so the contract example (`DROPOFF` 22.22) matches exactly. A fixed time step of 0.1 s would detect the arrival at 20.3 instead of 20.2167, and errors would accumulate at every stop.
  - **Faithful to the continuous model.** Since motion has a closed-form solution (D8), there is no need to sample it.
  - **Matches a real elevator controller**, which reacts to sensor events (floor sensor, door switch, button) rather than polling.
  - **Fits earlier decisions:** pausing the clock for the algorithm (D10) means not advancing to the next event until the `Response` arrives, and floor-pass reports (D9) are one more event type.
  - **Efficient:** work is done only when something happens.
- The GUI still animates smoothly, because it computes positions at any moment from the formulas (D15).

---

## Algorithm Requirements (for Phase 3)

- **R1 – Priority for the longest-waiting passengers:** the algorithm must give extra weight to passengers who have been waiting a long time, so no one gets "stuck". For example, the waiting cost grows faster than linearly with time. The exact method is chosen in the algorithm design phase.
- **R2 – Baseline for comparison:** we also implement a simple algorithm (e.g. nearest elevator) to compare the smart algorithm against.

---

## Metrics

| Metric | Calculation |
|---|---|
| **Total time** (primary metric) | `DROPOFF − ASSIGN`, average and maximum (retries linked, D4) |
| Waiting time | `PICKUP − ASSIGN` |
| Travel time | `DROPOFF − PICKUP` |
| Full arrivals | Number of retries (D4) |
| Failed requests | Number of timeouts (D10) |
| Algorithm response time | Milliseconds (D10), important for the ESP32 |

---

## Future Work
- **Live GUI view** during a running simulation (D15).
- **Endless demo mode** for the generator, for display only (D3).
