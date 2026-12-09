---
description: "Task list for feature 003 Request Generator"
---

# Tasks: Request Generator

**Input**: Design documents from `specs/003-request-generator/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required. Constitution principle V and decision T1 mandate TDD. Every test task MUST be
written first and MUST fail before its implementation task starts.

**Organization**: Tasks are grouped by user story. Each story can be implemented and tested on its
own once the foundational phase is done.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: The user story the task belongs to (US1–US4)

## Path Conventions

- Code goes in `src/generator/`. It is PC only: plain pytest and the full standard library are fine.
- Tests go in `tests/unit/generator/`. They are pytest only and are **not** added to
  `tests/mpy_runner.py`.
- Every test uses a fixed seed, so the statistical checks are deterministic (research R7).
- Configs: the contract example (`contracts/example.config.json`, which already has basements
  −2…−1 and the gapped E2) plus small inline configs from `tests/unit/generator/gen_fixtures.py`.

---

## Phase 1: Setup

- [X] T001 Create the package skeleton:
  - `src/generator/__init__.py`, `patterns.py`, `generator.py`, `cli.py`, `__main__.py`, each with
    a module docstring only.
  - Add `[project.scripts] generate = "generator.cli:main"` to `pyproject.toml` (research R1).
  - Reinstall with `pip install -e ".[dev]"` and check that `generate --help` fails only because
    `main` is missing.
- [X] T002 [P] Create `tests/unit/generator/gen_fixtures.py`:
  - `EXAMPLE`: the contract example config, loaded with `contract_io.load_config`.
  - `config(floors, elevators, metadata=None, seed=1)`: builds a contract config dict.
  - `lift(id, floors)`: an elevator dict with E1's motion values.
  - `count_kinds(requests, lobby)`: returns the shares of from-lobby, to-lobby and between trips.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The lobby rule and the valid-pair table that every story draws from.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T003 Write failing tests in `tests/unit/generator/test_patterns.py`, foundation section:
  - `lobby_floor`: `lobby_floor` from the metadata wins (for example 3). Without it, the lobby is 0
    when 0 is a building floor, otherwise the lowest floor (for example a building of 1…9 gives 1)
    (FR-009).
  - `TripTable(EXAMPLE)`:
    - every pair has `src ≠ dst` and is served by E1 or E2;
    - `(-2, 15)` is present (E1 serves both);
    - `from_lobby` holds `(0, f)` for all 22 other floors;
    - `between` contains no pair that touches 0.
  - A config where E1 serves {0, 1} and E2 serves {5, 6}: `(1, 5)` is not in `any` (FR-005).
  - A config whose only elevator serves one floor raises `ValueError` with a clear message.
  - Lists are sorted, and building the table twice gives equal lists.

  Fields follow data-model.md TripTable.lobby, TripTable.from_lobby, TripTable.to_lobby,
  TripTable.between and TripTable.any.
- [X] T004 Implement `lobby_floor(config)` and `TripTable` in `src/generator/patterns.py`, per
  research R4. Floors come from `elevator_core.rules.floors_from_contract`. `T003` must pass.

**Checkpoint**: valid pairs are available.

---

## Phase 3: User Story 1 - Generate a reproducible request list (Priority: P1) 🎯 MVP

**Goal**: `RequestGenerator(config, pattern, duration_s, rate_per_min).generate()` returns a
contract-valid, reproducible list.

**Independent Test**: generate from the example twice, compare the lists, and pass them through
`contract_io` (write, then read).

- [X] T005 [US1] Write failing tests in `tests/unit/generator/test_generator.py`. Use the
  `interfloor` pattern at 10/min unless a test says otherwise:
  - Write with `write_requests` to `tmp_path`, then read back with `read_requests(path, EXAMPLE)`.
    This must succeed (SC-001, acceptance 1).
  - Two runs give equal lists, and two written files are byte-identical (SC-002, acceptance 2).
  - Changing the config `seed` changes the list (acceptance 3).
  - With `duration_s=600`, every `time_s` is in [0, 600] (FR-006, acceptance 4).
  - IDs are `R1…Rn` in order, and times are strictly increasing with at most 3 decimals (FR-004,
    research R3).
  - `duration_s=0` gives an empty list.
  - At 1,000/min for 600 s the list is still strictly increasing and passes the reader (edge case).
  - The generator does not touch the global `random` state: seeding `random` differently beforehand
    gives the same list (FR-003).
- [X] T006 [US1] Implement `RequestGenerator` in `src/generator/generator.py`, per research R2
  and R3 and data-model.md RequestGenerator.config, RequestGenerator.duration_s and
  RequestGenerator.rate_per_min:
  - Arrivals: exponential gaps from `-log(1-u)/λ`, stopping at the first `t > duration`.
  - Times: rounded to 3 decimals, with a bump of 0.001 when not increasing.
  - Trips: drawn with `TrafficPattern.pick_trip` (a minimal `interfloor` is enough for now; `T009`
    adds the rest).
  - IDs: `R1…Rn`.
  - Export it from `src/generator/__init__.py`.

  `T005` must pass.

**Checkpoint**: MVP. A reproducible, contract-valid list exists.

---

## Phase 4: User Story 2 - Realistic traffic patterns (Priority: P2)

**Goal**: the four patterns with the D3 mixes, and the default pattern from `building_type`.

**Independent Test**: count trip kinds over at least 2,000 requests per pattern.

- [X] T007 [P] [US2] Write failing tests in `tests/unit/generator/test_patterns.py`, patterns
  section. Each pattern runs on `EXAMPLE` at 100/min over 3,600 s (about 6,000 requests):
  - `up_peak`: 85/10/5 within ±3 pp (SC-003, acceptance 1).
  - `down_peak`: 5/10/85 (acceptance 2).
  - `lunch`: 40/20/40 (acceptance 3).
  - `interfloor`: the from-lobby share is close to its uniform share over the valid pairs (±3 pp),
    and every floor appears as an origin (acceptance 4).
  - `pattern_for("office")` is `up_peak`, `"residential"` is `down_peak`, and `"hotel"` or `None`
    is `interfloor` (FR-008, acceptance 5).
  - A building with `lobby_floor` 3: `up_peak` trips mostly start at 3 (acceptance 6).
  - Renormalization: in a config where no elevator links the lobby with another floor, `up_peak`
    yields only `between` trips without error (research R4).
  - `pick_trip` with fixed `u` values returns the expected pair (unit-level check of the cumulative
    walk).
- [X] T008 [US2] Write failing tests in `tests/unit/generator/test_generator.py`: with no `pattern`
  argument, `RequestGenerator(EXAMPLE).pattern.name == "up_peak"` (office).
- [X] T009 [US2] Implement `TrafficPattern`, `PATTERNS` and `pattern_for` in
  `src/generator/patterns.py`, per research R4 and data-model.md TrafficPattern.name and
  TrafficPattern.shares. Use the default pattern in `RequestGenerator`. `T007` and `T008` must pass.

**Checkpoint**: all four patterns behave as specified.

---

## Phase 5: User Story 3 - Arrival rate (Priority: P3)

**Goal**: Poisson arrivals at the default or an explicit rate, constant for the whole duration.

**Independent Test**: measure the count and the gaps of long files.

- [X] T010 [P] [US3] Write failing tests in `tests/unit/generator/test_rate.py`:
  - `default_rate`: `up_peak` with 900 gives 21.6, `down_peak` 21.6, `lunch` 10.8, `interfloor`
    5.4, and no occupants gives 10.0 (FR-012, acceptance 2–3).
  - 10/min over 3,600 s gives 540…660 requests (SC-004, acceptance 1).
  - The mean gap is within 10% of 6 s. Some gaps are under 1 s, and some over 15 s (FR-011,
    acceptance 4).
  - `RequestGenerator(EXAMPLE)` with defaults has `rate_per_min == 21.6`, and its 3,600 s list
    holds 1,166…1,426 requests. This is more than 900 occupants: there is no cap (FR-013,
    acceptance 5).
  - The first and second halves of a long run have similar counts (within 15%), so the rate is
    constant.
- [X] T011 [US3] Implement `default_rate` in `src/generator/generator.py` per research R5 and use
  it when `rate_per_min` is `None`. Export it from `__init__.py`. `T010` must pass.

**Checkpoint**: the rate behaves as specified.

---

## Phase 6: User Story 4 - Command-line use (Priority: P4)

**Goal**: the `generate` command from [contracts/cli.md](contracts/cli.md).

**Independent Test**: run `main([...])` with valid and invalid options.

- [X] T012 [P] [US4] Write failing tests in `tests/unit/generator/test_cli.py`. Call
  `generator.cli.main(argv)` directly, and use `monkeypatch.chdir(tmp_path)` where needed:
  - A valid run writes the file, returns 0, and prints one line with the count, pattern, rate,
    duration and seed (acceptance 1).
  - Two runs give byte-identical files (SC-002).
  - `--pattern nope`, `--duration -1` and `--rate 0` each exit with code 2, the message names the
    option, and no file is created (acceptance 2).
  - An invalid config (copy the example and break one rule) exits with code 2, the stderr shows the
    "contract §13 rule" message, and no file is created (acceptance 3).
  - With no `--out`, `requests.csv` is written in the current folder (acceptance 4).
  - `python -m generator --help` exits with code 0 (subprocess).
- [X] T013 [US4] Implement `main` in `src/generator/cli.py` and `src/generator/__main__.py`, per
  research R6. `T012` must pass. Then run `generate --config contracts/example.config.json --out
  /tmp/r.csv` once by hand.

**Checkpoint**: all user stories are done.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T014 [P] Add a performance test in `tests/unit/generator/test_rate.py`: one hour of `up_peak`
  on `EXAMPLE`, with the write, in under 2 s (SC-005).
- [ ] T015 [P] Update `README.md`: the status table (003 done), a "Generating requests" section with
  the example command and options, and a link to `specs/003-request-generator/`.
- [ ] T016 Run every scenario in [quickstart.md](quickstart.md) and `scripts/test_all.sh`. Fix any
  mismatch, and record the measured counts in quickstart.md if they differ.

---

## Dependencies & Execution Order

- **Setup (T001–T002)** → **Foundational (T003–T004)** → user stories.
- **US1 (T005–T006)** comes first, because US2–US4 extend `RequestGenerator`.
- **US2 (T007–T009)** and **US3 (T010–T011)** both depend only on US1. They touch different source
  functions, but `T009` and `T011` both edit `RequestGenerator`, so run them one after the other.
- **US4 (T012–T013)** needs US1–US3, since the defaults show in the summary line.
- **Polish (T014–T016)** comes last.

### Parallel Opportunities

- `T002` alongside `T001`.
- The test tasks `T007`, `T010` and `T012` can be written together once US1 is done (different
  files).
- `T014` and `T015` alongside each other.

## Implementation Strategy

1. **MVP:** Phases 1–3 give a contract-valid, reproducible file. Commit.
2. Add US2, then US3, then US4, committing after each story (green tests at every commit).
3. Polish, update the README, then push and open a PR when asked.
