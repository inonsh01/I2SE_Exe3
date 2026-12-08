# Research: Core Foundation (001)

Decisions taken while planning feature 001. Project-wide decisions are in
[`docs/design/decisions.md`](../../docs/design/decisions.md) and are not repeated here.

---

## R1. Python version and packaging

- **Decision:** Python ≥ 3.11 on the PC. One `pyproject.toml` at the repository root with a `src/`
  layout: `src/elevator_core` and `src/contract_io` are top-level packages, installed in editable
  mode (`pip install -e ".[dev]"`). CI uses Python 3.12.
- **Rationale:** a single installable project lets later features add packages (`simulator`,
  `generator`, …) and command-line entry points without restructuring. Editable install keeps
  imports identical in tests and in later tools.
- **Alternatives:** `sys.path` hacks in tests (fragile); one project per package (overkill for a
  course project).

## R2. Schema validation on the PC

- **Decision:** `jsonschema` with `Draft202012Validator`, loading the schema directly from
  `contracts/elevator-contract.schema.json` (located relative to the repository, never copied).
  Error messages are built from the validator error's JSON path plus a short reason, e.g.
  `building.elevators[1]: unknown key 'speed'`.
- **Rationale:** the contract's schema is Draft 2020-12, and `jsonschema` is the reference
  implementation. Reading the file in place keeps a single source of truth (P1).
- **Alternatives:** hand-written validation (duplicates the schema, drifts); copying the schema
  into the package (two copies of the contract).
- **Scope:** `contract_io` only. The shared core never imports `jsonschema` (D11).

## R3. Contract §13 rules beyond the schema

- **Decision:** implement each rule as a separate check function with its own message, run after
  schema validation: rules 1–5 and 7 on configs, rule 6 per requests row, rule 8 on responses.
- **Rationale:** one function per rule maps one-to-one to tests (SC-001) and to readable messages
  (FR-003).

## R4. CSV handling and number format

- **Decision:** Python's `csv` module (PC only). Times written with `f"{t:.3f}"` (D18). Reading
  accepts `\n` and `\r\n`. Header must match exactly. Rows are validated for type and sorting.
- **Rationale:** standard library, handles quoting and line endings. Fixed 3 decimals make files
  byte-reproducible (invariant 8 in the testing strategy).

## R5. Running shared tests on MicroPython

- **Decision:**
  - Shared-module tests (`tests/unit/core/`) are written in a **MicroPython-compatible style**:
    plain `test_*` functions with `assert`, no pytest fixtures, no `parametrize`, no `pytest.approx`.
    A tiny helper `approx(a, b, eps=0.001)` lives in `tests/unit/core/helpers.py`.
  - `pytest` collects them normally on CPython.
  - A minimal runner, `tests/mpy_runner.py`, imports each test module, calls every `test_*`
    function, prints pass or fail, and exits non-zero on any failure. It runs on MicroPython and
    CPython.
  - MicroPython's **Unix port**: on CI installed with `apt-get install micropython` (Ubuntu), locally
    with `brew install micropython` (macOS).
- **Rationale:** pytest does not run on MicroPython. One set of test files on both runtimes is the
  simplest way to prove SC-005 and FR-022.
- **Alternatives:** separate test copies per runtime (drift); building MicroPython from source in
  CI (slow).
- **Known limit:** the Unix port uses double-precision floats, while the ESP32 port uses single
  precision. Precision differences are handled by the 0.01 tie tolerance (A4) and checked on the
  real board by the hardware checklist (T5).

## R6. MicroPython-compatible subset for the shared core

- **Decision:** in `elevator_core`, use only: plain classes, functions, `list`, `dict`, `tuple`,
  `str`, `bytes`, `math`, `json`, f-strings, `sorted(key=…)`, exceptions. Avoid: `dataclasses`,
  `enum` (use string constants such as `"up"`, `"down"`, `"idle"`), `abc` (use a base class whose
  methods raise `NotImplementedError`), `typing` at runtime, `csv`, third-party packages, reliance
  on dict ordering in logic.
- **Rationale:** these are all available in MicroPython 1.2x. The CI MicroPython run catches
  anything missed (US4 scenario 3).

## R7. Motion model formulas

- **Decision:** with `v` = top speed, `a` = acceleration, distance `d ≥ 0`:
  - **Trapezoid** (`d ≥ v²/a`): accelerate for `t₁ = v/a` (covering `v²/2a`), cruise for
    `(d − v²/a)/v`, decelerate for `t₁`. Total `d/v + v/a`.
  - **Triangle** (`d < v²/a`): peak speed `v_p = √(a·d)`, accelerate for `√(d/a)`, decelerate for
    `√(d/a)`. Total `2·√(d/a)`.
  - **Position** at elapsed time `e`: piecewise from these phases, clamped to the origin for `e ≤ 0`
    and to the destination for `e ≥ total`, signed by direction.
  - **Speed** at elapsed `e`: from the same phases. Braking distance `s(e)²/(2a)`.
  - **Can stop at floor `f`:** `f` is ahead in the direction of travel and
    `|f − position(e)| ≥ braking distance − 1e-9`.
- **Check:** E1 (`v` 0.8, `a` 0.3): 7 floors → 7/0.8 + 0.8/0.3 = 11.4167 s. 1 floor → triangle,
  2·√(1/0.3) = 3.6515 s. Braking distance at top speed 0.64/0.6 = 1.0667 floors. These match the
  spec's acceptance scenarios.

## R8. LOOK queue with direction-aware pickups

- **Decision:** the queue stores floors only (exactly the contract's `queue`) plus the elevator's
  current direction (`"up"`, `"down"`, `"idle"`). Its order is split into **passes**: maximal runs
  in one direction, starting from the current floor and direction. Inserting a trip `src → dst`
  with travel direction `dir`:
  1. Find the first pass that travels in `dir` and reaches `src` ahead of the elevator. A pass
     also accepts `src` at its last floor if the following pass travels in `dir` (the elevator
     turns there and leaves in the passenger's direction).
  2. If none, append new passes so that one reaches `src` in `dir`.
  3. Insert `src` into that pass in sorted order (ascending for up, descending for down), unless
     already present.
  4. Insert `dst` after `src` in the same pass if it lies further along, otherwise in the next pass
     in `dir`, creating passes as needed. No duplicates within a pass.
  5. An idle elevator takes the direction toward `src` (or `dir` if already at `src`).
- **Check against the spec:**

  | Start | Trip | Result |
  |---|---|---|
  | floor 4 up, `[7, 10]` | 8 → 2 (down) | `[7, 10, 8, 2]` |
  | floor 4 up, `[7, 10]` | 5 → 9 (up) | `[5, 7, 9, 10]` |
  | floor 4 up, `[7, 10]` | 2 → 6 (up) | `[7, 10, 2, 6]` (2 is the turning point of a down pass, then up) |
  | floor 4 up, `[7, 10]` | 7 → 9 (up) | `[7, 9, 10]` (7 not duplicated) |
- **Rationale:** floors-only storage keeps the queue identical to what `ElevatorState` reports, and
  derived passes avoid duplicating state.

## R9. Protocol framing and session errors

- **Decision:** one UTF-8 JSON object per line, `\n`-terminated. `LineBuffer` keeps trailing
  partial data, splits on `\n`, strips a trailing `\r`, and ignores empty lines. `AlgorithmSession`
  takes an optional `on_error(message)` callback (default: print). Malformed JSON, non-object JSON
  and unknown shapes call `on_error` and return `None`.
- **Rationale:** simple, works identically on MicroPython (`json`, `bytes.split`), and keeps one bad
  line from ending a session (FR-020).

## R10. Continuous integration

- **Decision:** `.github/workflows/tests.yml` with triggers `push` (all branches),
  `pull_request` (to `main`), and `workflow_dispatch`. Two jobs:
  - **cpython:** set up Python 3.12, `pip install -e ".[dev]"`, run `pytest`.
  - **micropython:** install the Unix port, run `micropython tests/mpy_runner.py`.
  `scripts/test_all.sh` runs both locally (FR-024).
- **Rationale:** matches T4 exactly, and two separate jobs show clearly which runtime failed.
