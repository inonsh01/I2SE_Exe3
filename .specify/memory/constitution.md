<!--
Sync Impact Report
- Version change: 1.1.2 → 1.2.0 (MINOR: test-first and CI gate added to Principle V)
- Previous: 1.1.1 → 1.1.2 (PATCH: golden test values and decision ID ranges updated for Phase 3)
- Previous: 1.1.0 → 1.1.1 (PATCH: technology line updated with Phase 2 decisions D12–D17)
- Previous: 1.0.0 → 1.1.0 (MINOR: materially expanded guidance)
- Modified principles:
  II. Any Compliant Algorithm Runs on Our Simulator: the simulator makes no decisions; it
      operates elevators by fixed rules (wording clarified)
  IV. One Allocation Behavior, Two Targets → One Allocation Core, Two Targets
      (single shared Python core on CPython + MicroPython, per decision D11)
- Added sections: Technology line in Optimization Objective & System Constraints
- Removed sections: none
- Deferred TODOs: transport protocol, WiFi vs BLE and GUI choices are decided in Phase 2
-->


# Smart Elevator Allocation System Constitution

## Core Principles

### I. Shared Contract Is Immutable (NON-NEGOTIABLE)

The class contract in `contracts/` (`CONTRACT.md`, `elevator-contract.schema.json`,
`example.config.json`) is the single source of truth for all data exchanged between components.

- Every file and message we produce or consume (`config.json`, `requests.csv`, `Request`,
  `Response`, `ElevatorState`, `output.csv`) MUST validate against the contract exactly.
- We MUST NOT add, rename, or remove keys, columns, or message fields. A solution that requires
  changing the contract is rejected.
- Gaps or ambiguities in the contract MUST be resolved inside our components and recorded in
  `docs/design/decisions.md`. They are never patched by extending the contract.
- All rules in contract section 13 MUST be enforced in code, not only by the schema.

Rationale: the lecturer fixed the contract so that every team's generator, simulator and
algorithm interoperate.

### II. Any Compliant Algorithm Runs on Our Simulator

- The allocation algorithm MUST run as a separate program that talks to the simulator over the
  network using contract JSON messages only.
- Our Python algorithm, our ESP32 firmware, and other teams' algorithms MUST all connect through
  the same interface, with no code changes in the simulator.
- The simulator MUST NOT assume anything about an algorithm beyond the contract.
- All choices in the system are made by the algorithm, expressed as `Response.elevator_id`.
  The simulator MUST NOT make decisions: it represents the physical elevators, carries out the
  algorithm's instructions, and operates each elevator by fixed, documented rules (motion,
  doors, and the LOOK stop-ordering rule, D1) that are known in advance and never vary.
- One failing request (timeout or invalid response) MUST NOT stop the simulation. It is logged,
  counted, and the run continues.

Rationale: interoperability is the main purpose of the shared contract and the main way we
compare algorithms fairly.

### III. Simulator Inputs Are Contract-Only

- The simulator's only inputs are `config.json` and `requests.csv`. It MUST NOT have private
  settings or hidden parameters. Any value it needs is either read from these files or derived
  from them by a documented formula.
- All randomness MUST come from a generator seeded with the `seed` in `config.json`. The same
  inputs MUST produce the same `output.csv`.
- Simulation time is virtual. The clock MUST pause while waiting for the algorithm, so network
  latency never changes simulation results. Real latency is measured and reported separately.
- Scenario settings (duration, traffic pattern, rate) belong to the request generator only, as
  command-line parameters. The generator reads `seed` from `config.json` and always produces a
  finite, sorted `requests.csv`.

Rationale: anyone who brings contract-compliant files gets exactly the same behavior, and two
algorithms can be compared on identical inputs.

### IV. One Allocation Core, Two Targets

- The allocation logic MUST be a single shared Python core that runs unchanged on the PC
  (CPython) and on the ESP32 (MicroPython). There is no second implementation.
- The core MUST use only the Python subset MicroPython supports: no third-party libraries, no
  `dataclasses`, and no runtime dependency on `typing`. Platform-specific code (WiFi, sockets)
  lives in a thin, separate layer.
- For the same sequence of `Request` and `ElevatorState` messages, both targets MUST return the
  same `Response`. This MUST be verified with shared test vectors (input messages + expected
  responses) run on both CPython and MicroPython.
- The core MUST respect microcontroller limits: bounded memory, no unbounded growth, and a
  response well under the simulator timeout.

Rationale: the assignment requires simulating the method and then running it on real hardware.
One shared core keeps the two targets from drifting apart.

### V. Design Before Code, Verified by Tests

- No implementation starts before its spec and plan exist and reference the relevant decisions.
- The worked example in contract section 12 MUST be an automated test of the simulator's motion
  and door timing, run with `std = 0`: `PICKUP` 5.100 and `DROPOFF` 22.217 (the contract shows
  22.22), within 0.001 (D6, D18).
- Every metric MUST be computable from `output.csv` alone, linking retry requests (`R5-2`,
  `R5-3`, ...) to their original request.
- Each component (generator, simulator, algorithm, firmware, GUI) MUST be testable on its own,
  using contract files and messages as fixtures.
- The elevator core and the simulator are developed test-first (T1). The test suite and the
  MicroPython vectors MUST pass in CI before a change is merged into `main` (T4). The full
  strategy is in `docs/design/testing-strategy.md`.

Rationale: this is a design course. Decisions are made and documented first, and tests prove
the code follows them.

## Optimization Objective & System Constraints

- **Objective:** minimize the total passenger time, `DROPOFF − ASSIGN`, as defined in contract
  section 12. For retried requests, total time runs from the original `ASSIGN` to the final
  `DROPOFF`.
- **Fairness:** the allocation method MUST give increasing priority to passengers who have been
  waiting longer, so that no passenger waits excessively. Both average and maximum total time
  are reported.
- **Baseline:** a simple reference algorithm (e.g. nearest elevator) MUST be implemented so the
  smart algorithm's results can be compared against it.
- **Reported metrics:** total, waiting and travel time (average and maximum), number of full
  arrivals, number of failed requests, and algorithm response latency.
- **Units:** time in seconds from t=0, floors as integers, speed in floors/s, acceleration in
  floors/s², exactly as in the contract.
- **Technology:** Python (CPython) for the simulator, generator, GUI and PC algorithm;
  MicroPython on the ESP32 (D11). ESP32 link over WiFi (D12); TCP with one JSON message per
  line (D13); discrete-event simulation engine (D17); pygame + matplotlib for the GUI (D16).
  The full architecture is in `docs/design/architecture.md`.

## Development Workflow

- Work proceeds in phases: (0) setup and constitution, (1) problem definition and contracts,
  (2) high-level design, (3) low-level design and allocation method, (4) testing strategy,
  (5) implementation features: generator, simulator, GUI, ESP32 and communication, results and
  conclusions.
- Each implementation feature follows the Spec Kit flow: `/speckit-specify` →
  (`/speckit-clarify`) → `/speckit-plan` → `/speckit-tasks` → `/speckit-implement`.
- Design decisions are recorded in `docs/design/decisions.md` with the problem, the decision and
  the reason. Specs and plans reference decisions by ID (P1–P4, D1–D19, R1–R2, A1–A5, T1–T5).
- A change that affects a recorded decision MUST update `decisions.md` in the same change.

## Governance

- This constitution overrides other project practices. Every spec, plan and review MUST check
  compliance with the Core Principles. A violation MUST be justified in the plan's complexity
  section or removed.
- Amendments are made by editing this file, with a Sync Impact Report and a version bump:
  MAJOR for removing or redefining a principle, MINOR for adding a principle or section,
  PATCH for wording fixes.
- The contract itself is outside this constitution's authority. Principle I cannot be amended
  unless the course staff change the contract.

**Version**: 1.2.0 | **Ratified**: 2026-12-08 | **Last Amended**: 2026-12-08
