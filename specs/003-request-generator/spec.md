# Feature Specification: Request Generator

**Feature Branch**: `003-request-generator`

**Created**: 2026-12-08

**Status**: Draft

**Input**: User description: "Request generator (feature 003), PC only: reads a contract config.json and writes a contract requests.csv. Poisson arrivals at a rate per minute; RNG seeded from the config's seed so the same inputs always give the same file; traffic patterns up_peak, down_peak, lunch, interfloor with the trip mixes of D3; default pattern from the building type; default rate from occupants; lobby = lobby_floor, else 0, else lowest floor; only (src, dst) pairs with src ≠ dst served by at least one elevator; output sorted by time then request_id, IDs R1..Rn, times with 3 decimals. CLI generate --config --duration --pattern --rate --out. Finite duration only. Out of scope: the simulator, retries, endless demo mode."

**Design sources**: [`decisions.md`](../../docs/design/decisions.md) (D3, D4, D18, P1–P4),
[`low-level-design.md`](../../docs/design/low-level-design.md) §3, constitution principle III.

## Clarifications

### Session 2026-12-08

- Q: The peak rate from occupants held for the default 3,600 s gives more requests than occupants.
  Should the rate stay constant for the whole duration, or should the total be capped? → A: Constant
  rate for the whole duration. A resident can use the elevator more than once (going out and coming
  back), so the number of requests is not limited by the number of occupants. For a realistic
  5-minute peak, run with `--duration 300`. Recorded in D3.

## User Scenarios & Testing *(mandatory)*

The users are the person running experiments (generating the same request list for every algorithm
they compare), the simulator (which reads the file), and other teams, who can feed our file to their
simulator because it follows the shared contract.

### User Story 1 - Generate a reproducible request list (Priority: P1)

A user points the generator at a building configuration and gets a requests file in exactly the
contract format. Running it again with the same inputs produces a byte-identical file, so two
algorithms can be compared on exactly the same passengers.

**Why this priority**: assignment item 7. Every simulation run starts from a requests file, and fair
comparison depends on reproducibility (P3).

**Independent Test**: generate from the contract's example config twice, compare the files byte
for byte, and load the file with the contract reader from feature 001.

**Acceptance Scenarios**:

1. **Given** the contract's example config and default options, **When** the generator runs,
   **Then** it writes a requests file that the contract reader accepts (header, sorting, 3-decimal
   times, every request served by some elevator).
2. **Given** the same config and options, **When** the generator runs twice, **Then** both files are
   byte-identical.
3. **Given** the same config with a different `seed`, **When** the generator runs, **Then** the
   request list is different.
4. **Given** a duration of 600 s, **When** the generator runs, **Then** every request time is
   between 0 and 600 s.
5. **Given** request IDs, **When** the file is read, **Then** they are `R1`, `R2`, … in file order.

---

### User Story 2 - Realistic traffic patterns (Priority: P2)

A user chooses a traffic pattern (everyone arriving, everyone leaving, lunch, normal daytime), or
lets the building type choose it, and the trips follow that pattern's mix of origins and
destinations.

**Why this priority**: algorithms behave very differently under morning rush and daytime traffic.
The experiments in the conclusions need each pattern (D3).

**Independent Test**: generate a large file per pattern and measure the share of trips from the
lobby, to the lobby, and between other floors.

**Acceptance Scenarios**:

1. **Given** pattern `up_peak` and at least 2,000 requests, **When** trips are counted, **Then**
   about 85% start at the lobby, about 10% are between other floors, and about 5% go to the lobby
   (each within ±3 percentage points).
2. **Given** pattern `down_peak`, **Then** about 85% go to the lobby, 10% are between other floors,
   and 5% start at the lobby.
3. **Given** pattern `lunch`, **Then** about 40% go to the lobby, 40% start at the lobby, and 20%
   are between other floors.
4. **Given** pattern `interfloor`, **Then** origins and destinations are spread over all floors
   without a preference for the lobby.
5. **Given** no pattern option and building type `office`, **When** the generator runs, **Then**
   `up_peak` is used. For `residential`, `down_peak`. For other types, or no metadata,
   `interfloor`.
6. **Given** a building with a `lobby_floor` other than 0, **When** `up_peak` is generated, **Then**
   lobby trips start at that floor.

---

### User Story 3 - Arrival rate (Priority: P3)

Requests arrive at random, independent moments at a chosen average rate, as real passengers do.
The rate comes from the building's number of occupants and the pattern, or the user sets it
explicitly.

**Why this priority**: the rate controls how loaded the elevators are, which is the main variable
in the experiments.

**Independent Test**: generate long files and compare the measured requests per minute with the
expected rate. Check that the gaps between requests vary like independent arrivals.

**Acceptance Scenarios**:

1. **Given** an explicit rate of 10 requests per minute and a duration of 3,600 s, **When** the file
   is generated, **Then** it holds about 600 requests (within ±10%).
2. **Given** the example config (900 occupants), `up_peak` and no rate option, **When** the default
   rate is computed, **Then** it is 21.6 requests per minute (12% of occupants per 5 minutes). For
   `lunch` it is half that, and for `interfloor` a quarter.
3. **Given** a config without `occupants` and no rate option, **Then** the rate is 10 requests per
   minute.
4. **Given** a generated file, **When** the gaps between consecutive requests are measured,
   **Then** their average is close to 60 / rate seconds, and short and long gaps both occur, as
   with independent random arrivals.
5. **Given** the example config, `up_peak` and the default 3,600 s, **When** the file is generated,
   **Then** it holds about 1,296 requests (21.6 × 60, within ±10%), even though that is more than
   the 900 occupants: residents can travel more than once, so the count is not capped.

---

### User Story 4 - Command-line use (Priority: P4)

A user runs one command with the options from D3 and gets the file, or a clear error message if an
option or the config is invalid.

**Why this priority**: this is how the generator is used in experiments and in the demo. It is a
thin layer over User Stories 1–3.

**Independent Test**: run the command with valid and invalid options and check the file and the
messages.

**Acceptance Scenarios**:

1. **Given** `generate --config contracts/example.config.json --out reqs.csv`, **When** run,
   **Then** `reqs.csv` is written and a one-line summary is printed (count, pattern, rate,
   duration).
2. **Given** an unknown pattern name, a negative duration, or a rate of 0 or less, **When** run,
   **Then** the command fails with a message naming the bad option, and writes no file.
3. **Given** an invalid config, **When** run, **Then** the command fails with the contract
   validation message from feature 001, and writes no file.
4. **Given** no `--out`, **When** run, **Then** the file is `requests.csv` in the current folder.

---

### Edge Cases

- A duration of 0 produces a file with only the header.
- A building where no elevator serves the lobby together with any other floor cannot produce lobby
  trips. The generator draws again and, if no valid trip exists at all, fails with a clear message.
- Elevators with gaps (E2 in the example serves 0 and 10–20) and basements: only floor pairs that
  some elevator serves are produced. Basements count as ordinary non-lobby floors.
- No `lobby_floor` in the metadata: the lobby is floor 0 if it is a building floor, otherwise the
  lowest floor.
- Two requests at the same time (3-decimal rounding): they keep their ID order, as the contract
  requires.
- A very high rate (for example 1,000 per minute) still produces a valid, sorted file.

## Requirements *(mandatory)*

### Functional Requirements

**File and reproducibility (User Story 1)**

- **FR-001**: The generator MUST read a building configuration and validate it with the contract
  rules from feature 001 before generating anything.
- **FR-002**: The generator MUST write the requests file in exactly the contract format (§11):
  header, rows sorted by time then `request_id`, times with 3 decimals (D18).
- **FR-003**: All randomness MUST come from a single generator seeded with the config's `seed`, so
  identical inputs always give a byte-identical file. No other source of randomness or setting may
  affect the output (P3, P4).
- **FR-004**: Request IDs MUST be `R1` … `Rn` in time order.
- **FR-005**: Every request MUST satisfy contract §13 rule 6: `src ≠ dst`, and at least one elevator
  serves both.
- **FR-006**: Every request time MUST be at least 0 and at most the duration.

**Patterns (User Story 2)**

- **FR-007**: The generator MUST support the patterns `up_peak`, `down_peak`, `lunch` and
  `interfloor` with the trip mixes in D3.
- **FR-008**: Without a pattern option, the pattern MUST follow `metadata.building_type`: `office`
  → `up_peak`, `residential` → `down_peak`, anything else or missing → `interfloor`.
- **FR-009**: The lobby MUST be `lobby_floor` if given, else floor 0 if it is a building floor, else
  the lowest building floor.
- **FR-010**: Non-lobby floors in a trip MUST be chosen uniformly among the floors that make a valid
  pair (FR-005). A drawn pair that no elevator serves is drawn again.

**Rate (User Story 3)**

- **FR-011**: Arrivals MUST be a Poisson process: independent, exponentially distributed gaps with
  mean `60 / rate` seconds.
- **FR-012**: Without a rate option, the rate MUST be 12% of `occupants` per 5 minutes for
  `up_peak` and `down_peak`, half of that for `lunch`, and a quarter for `interfloor`. Without
  `occupants`, it MUST be 10 requests per minute.
- **FR-013**: The rate MUST stay constant for the whole duration, and the number of requests MUST
  NOT be capped by the number of occupants (residents can travel more than once).

**Command line (User Story 4)**

- **FR-014**: A `generate` command MUST accept `--config` (required), `--duration` (default 3600),
  `--pattern`, `--rate` and `--out` (default `requests.csv`), as in D3.
- **FR-015**: Invalid options or configs MUST stop the command with a message naming the problem,
  without writing a file. A successful run prints a one-line summary.
- **FR-016**: The generator MUST also be usable as a library function that returns the list of
  requests, so tests and later features can use it without files.

### Key Entities

- **Building configuration**: the contract config: floors, elevators (served floors), metadata
  (`building_type`, `lobby_floor`, `occupants`), and the `seed`.
- **Traffic pattern**: a named mix of trip kinds (from lobby, to lobby, between floors) with
  their shares.
- **Generated request**: a contract `Request` (ID, time, source floor, destination floor).
- **Requests file**: the contract `requests.csv`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of generated files pass the contract reader from feature 001, for every pattern,
  on the contract example config and on at least one config with basements and gaps.
- **SC-002**: Running the generator twice with the same inputs gives byte-identical files.
- **SC-003**: Over at least 2,000 requests, every pattern's trip mix is within ±3 percentage points
  of its D3 shares.
- **SC-004**: Over 3,600 s at 10 requests per minute, the request count is within ±10% of 600.
- **SC-005**: Generating one hour of peak traffic for the example building takes under 2 seconds.

## Assumptions

- The contract reader and writer from feature 001 are reused, so the file format is defined in one
  place.
- Passenger retries after a full elevator (`R5-2`) are created by the simulator, not by the
  generator (D4).
- The generator produces a finite list. An endless demo mode is future work (D3).
- "Upper floor" in the pattern descriptions means any non-lobby floor, including basements.
- The simulator, the analysis and the GUI are out of scope.
- The contract files in `contracts/` are used as-is and never modified (P1).
