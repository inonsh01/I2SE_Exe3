# High-Level Architecture – Smart Elevator Allocation System

Phase 2 deliverable (assignment item 3): the main software components, assuming the allocation
method is both simulated on a PC and run on an ESP32 microcontroller. Class-level detail is in
[`low-level-design.md`](low-level-design.md), and the allocation method in
[`allocation-method.md`](allocation-method.md).

Decision IDs (P*, D*, R*) refer to [`decisions.md`](decisions.md). All data formats are defined by the
class contract ([`contracts/CONTRACT.md`](../../contracts/CONTRACT.md)) and are never extended (P1).

---

## 1. Components

```mermaid
flowchart LR
    CFG[/config.json/]
    REQ[/requests.csv/]
    OUT[/output.csv<br/>errors.log/]

    GEN[Generator]
    SIM[Simulator]
    ALGO[Algorithm service<br/>PC or ESP32]
    ANA[Analysis]
    GUI[GUI replay]
    LIVE[Live view]
    WHATIF[What-if experiments]

    CFG --> GEN
    GEN --> REQ
    CFG --> SIM
    REQ --> SIM
    SIM <-->|TCP, JSON lines<br/>Request / Response / ElevatorState| ALGO
    SIM --> OUT
    CFG --> ANA
    OUT --> ANA
    CFG --> GUI
    OUT --> GUI
    CFG --> LIVE
    REQ --> LIVE
    LIVE <-->|same TCP protocol| ALGO
    LIVE --> OUT
    CFG --> WHATIF
    REQ --> WHATIF
    WHATIF --> OUT
```

| # | Component | Package | Runs on | Responsibility |
|---|---|---|---|---|
| 0 | **Contract I/O** | `src/contract_io` | PC | Read and write `config.json`, `requests.csv` and `output.csv`. Validate against the schema and enforce the rules in contract §13. Every PC component uses it, so they all "speak contract" the same way. |
| ★ | **Elevator core** | `src/elevator_core` | PC + ESP32 | Shared, MicroPython-compatible code (D11): elevator rules (`rules`), allocation algorithms (`allocation`), and wire format (`protocol`). |
| 1 | **Generator** | `src/generator` | PC | `config.json` + traffic pattern parameters → finite, sorted `requests.csv` (D3). |
| 2 | **Simulator** | `src/simulator` | PC | Discrete-event simulation of the building (D17). Operates elevators by fixed rules, talks to the algorithm over TCP, writes `output.csv` and `errors.log`. Makes no decisions (D1). |
| 3 | **Algorithm service** | `src/algo_server`, `firmware/esp32` | PC or ESP32 | TCP server. Receives config, states and requests, and answers each request with a `Response`. Two thin wrappers around the same elevator core. |
| 4 | **Analysis** | `src/analysis` | PC | Metrics from `output.csv` (linking retries `R5-2`…), matplotlib charts (D16), and the run checker `check-run` (D21). |
| 5 | **GUI** | `src/gui` | PC | pygame replay of a run from `config.json` + `output.csv`, with side-by-side comparison (D15, D16). |
| 6 | **Live view** | `src/live` | PC | The simulator paced by a clock and drawn while it runs, with the algorithm's decisions and response times. Writes the same files as the simulator (D25). |
| 7 | **What-if experiments** | `src/whatif` | PC | Reassignment before pickup and parking of empty elevators. Needs messages the contract does not have, so it runs in-process only, from `scripts/experiments.py` (D24). |

---

## 2. The Shared Elevator Core

The core is the only code that runs on both targets. It must stay within the MicroPython subset:
no third-party libraries, no `dataclasses`, no runtime `typing` (D11, constitution IV).

| Module | Contents | Used by |
|---|---|---|
| `rules` | Trip time (trapezoid / triangle), position at time *t*, braking distance (D8). LOOK stop insertion (D1). | Simulator, algorithm, GUI, live view |
| `allocation` | Allocator interface + smart algorithm (with waiting-time priority, R1) + baselines (R2). Keeps a predicted model of each elevator, corrected by `ElevatorState`. | Algorithm service (and the what-if experiments, D24) |
| `protocol` | Identify a message by shape (D13), encode / decode one JSON line, handle one connection's byte stream. | Simulator, algorithm service |

Sharing `rules` guarantees that the algorithm's predictions use exactly the rules the simulator
applies. The simulator never imports `allocation` (P2). The boarding-time draw from `mean` / `std` /
`min` (D2) is used by the simulator only, so it lives in `src/simulator`.

---

## 3. Deployment

```mermaid
flowchart TB
    subgraph PC["PC (CPython)"]
        GEN[Generator]
        SIM[Simulator]
        ANA[Analysis]
        GUI[GUI]
        LIVE[Live view]
        SRV[algo_server]
        CORE1[elevator_core]
        SRV --- CORE1
        SIM --- CORE1
    end
    subgraph ESP["ESP32 (MicroPython)"]
        FW[firmware: WiFi + TCP server]
        CORE2[elevator_core<br/>same code]
        FW --- CORE2
    end
    OTHER["Another team's algorithm"]

    SIM -->|"--algo localhost:5000"| SRV
    SIM -->|"--algo 192.168.4.1:5000<br/>WiFi (D12)"| FW
    SIM -->|"--algo host:port"| OTHER
    LIVE -->|"--algo host:port"| FW
```

The ESP32 always runs its own WiFi access point `Elevator-ESP32` at the fixed address `192.168.4.1`
(D12). Switching algorithms means only changing the address. The simulator does not know or care what is
on the other side (P2, P3).

---

## 4. Simulator ↔ Algorithm Session (D13)

```mermaid
sequenceDiagram
    participant S as Simulator (client)
    participant A as Algorithm (server)
    S->>A: connect
    S->>A: config (once, contract §4)
    loop for each request
        S->>A: ElevatorState × all elevators (D9)
        S->>A: Request
        Note over S: clock paused (D10)
        A-->>S: Response {request_id, elevator_id}
        Note over S: timeout 5 s → errors.log, continue
        S->>A: ElevatorState on every change (no reply)
    end
    S->>A: close
```

- One JSON object per line. Message type is identified by its keys: `building` = config,
  `src` = `Request`, `queue` = `ElevatorState`.
- Only `Request` gets a reply.

---

## 5. Simulator Internals (High Level)

### 5.1 Discrete-event engine (D17)

The engine keeps a priority queue of future events ordered by time, and repeatedly takes the
earliest one, advances the clock to it, and handles it. Handling an event may schedule new events.

| Event | Handling |
|---|---|
| `REQUEST_ARRIVAL` | Send states + `Request`, wait for `Response`, insert `src` / `dst` into the assigned elevator's queue by LOOK, write `ASSIGN`. |
| `FLOOR_PASS` | Update the elevator's last floor, report `ElevatorState`. |
| `ELEVATOR_ARRIVE` | Elevator stopped at a floor, schedule `DOORS_OPEN` after `door_open_s`. |
| `DOORS_OPEN` | Write `DROPOFF` / `PICKUP` rows (D6), start the exit then boarding sequence (D7). |
| `PASSENGER_DONE` | One passenger finished exiting or boarding, schedule the next one or close the doors. |
| `DOORS_CLOSED` | Departure: compute the trip to the next stop (D8), schedule `FLOOR_PASS` events and `ELEVATOR_ARRIVE`. |

Full elevators produce retry requests `R5-2`, `R5-3`… (D4). A new stop may join the current trip
only if the elevator can still brake for it (D8).

### 5.2 Elevator states

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Moving: queue not empty
    Moving --> DoorsOpening: arrive at stop
    DoorsOpening --> Transfer: doors fully open
    Transfer --> DoorsClosing: exits then boardings done
    DoorsClosing --> Moving: queue not empty
    DoorsClosing --> Idle: queue empty
```

### 5.3 Simulator inputs and outputs

- **Inputs:** only `config.json` and `requests.csv` (P4). All randomness comes from `seed` (D2).
- **Outputs:** `output.csv` (contract §12), `errors.log` (failed requests, D10), and measured
  algorithm latency for the report.

---

## 6. GUI Design (D15, D16, D25)

```
 config.json + output.csv ──► FileEventSource ──► ReplayTimeline ──┐
                                                                   ├──► BuildingView (pygame)
 running LiveSimulation ──► LiveFeed ──► LiveTimeline ─────────────┘
```

- `ReplayTimeline` rebuilds each elevator's movement between stops from the motion model, so the
  renderer can ask "where is every elevator at time *t*?" at 60 frames per second.
- `LiveTimeline` answers the same questions from the state of a running simulation, so both use the
  same building drawing.
- Replay controls: play / pause, speed, seek, side-by-side comparison of two runs.
- Live controls: pause and speed. A live run cannot seek; replay its files afterwards.

---

## 7. How the Architecture Meets the Principles

| Principle | Where it is enforced |
|---|---|
| P1 Contract is fixed | `contract_io` validates every file. `protocol` sends pure contract messages. |
| P2 Any algorithm runs | The simulator talks to the algorithm only through TCP + contract messages, and never imports `allocation`. The `whatif` experiments are the one exception: they run in-process and are not part of a normal run (D24). |
| P3 Algorithm is a separate program | `algo_server` and `firmware/esp32` are standalone servers. |
| P4 No simulator settings | The simulator's only inputs are `config.json` and `requests.csv`. Traffic pattern settings live in the generator. |
| Constitution IV (one core) | `elevator_core` + `tests/vectors` run on CPython and MicroPython. |
| Constitution V (testable) | Each component reads and writes contract files, so each can be tested alone with fixtures. The contract example is an automated simulator test (D6). |
