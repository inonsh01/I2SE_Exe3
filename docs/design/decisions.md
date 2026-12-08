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

## Open for Phase 2 (High-Level Design)
- WiFi or BLE for the ESP32.
- Exact network protocol (e.g. TCP, WebSocket or HTTP).
- Folder structure and naming.
- GUI technology.
