# Feature Specification: Analysis and Run Checker

**Feature Branch**: `006-analysis`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: "Analysis (feature 006), PC only: load a run (config, output.csv,
optional errors.log), link retries R5, R5-2, … into one passenger journey (D4), compute the
metrics (total, waiting and travel time; full arrivals; failed requests), compare runs side by
side (smart vs baseline), save charts as images (D16). CLI `analyze --config --output [--errors]
[--compare]`. Also the run checker: the nine invariants of T2, checked from the files alone, as
the standalone CLI `check-run --config --requests --output [--errors]`, plus randomized invariant
runs in the test suite."

**Design sources**: [`decisions.md`](../../docs/design/decisions.md) (D4, D10, D16, D18, T2,
Metrics, and the new D21), [`low-level-design.md`](../../docs/design/low-level-design.md) §6,
[`testing-strategy.md`](../../docs/design/testing-strategy.md) §2.4–§2.5, constitution
principles I–III and V.

## User Scenarios & Testing *(mandatory)*

The users are the person running experiments (comparing the smart algorithm with the baseline
for the conclusions, assignment item 12), other teams (who want to check their own simulator's
output), and our own test suite.

### User Story 1 - Metrics for one run (Priority: P1)

A user points the tool at a finished run and gets the passenger metrics: total, waiting and
travel time, full arrivals and failed requests.

**Why this priority**: the metrics are how the algorithm is judged (the optimization goal,
assignment item 2) and the basis of the conclusions.

**Independent Test**: analyze the contract example run and a hand-made run with a retry chain
and a failed request, and compare with values worked out by hand.

**Acceptance Scenarios**:

1. **Given** the contract example run (`R1`: ASSIGN 3.100, PICKUP 5.100, DROPOFF 22.217), **When**
   it is analyzed, **Then** total time is 19.117 s, waiting 2.000 s, travel 17.117 s, 1 passenger
   delivered, 0 full arrivals, 0 failed.
2. **Given** a run where `R5` could not board and `R5-2` was delivered, **When** it is analyzed,
   **Then** they count as one passenger, with total time = `DROPOFF` of `R5-2` − `ASSIGN` of `R5`,
   and 1 full arrival (D4, D21).
3. **Given** a run whose `errors.log` lists a failed request, **When** it is analyzed with that
   log, **Then** the failure is counted, and a passenger who was never delivered is reported as
   undelivered and left out of the time statistics (D21).
4. **Given** any run, **When** it is analyzed, **Then** each time metric is shown as average,
   95th percentile and maximum.

---

### User Story 2 - Compare runs and save charts (Priority: P2)

A user compares two runs of the same requests (for example smart vs nearest) in one table, and
saves charts for the report.

**Why this priority**: the conclusions need a side-by-side comparison, and D16 calls for charts.

**Independent Test**: compare two hand-made runs with known values; save the charts and check
the image files.

**Acceptance Scenarios**:

1. **Given** two runs, **When** they are compared, **Then** one table shows every metric for both
   runs and the change of the second relative to the first, in percent.
2. **Given** runs whose passengers differ (different request files), **When** they are compared,
   **Then** the tool warns that the comparison is not like for like, and still shows it.
3. **Given** a chart folder, **When** the charts are requested, **Then** a waiting-time histogram
   per run and a comparison bar chart are saved as PNG images, and their paths are printed.

---

### User Story 3 - Check any run's files (Priority: P3)

A user (ours or another team's) checks that a run's files obey the nine invariants (T2), and gets
a pass/fail line per rule with the first violations.

**Why this priority**: it validates our simulator beyond its own unit tests, and lets other teams
validate theirs.

**Independent Test**: check a correct run (all pass), then runs corrupted on purpose, one per
rule, and confirm that each is caught by the right rule.

**Acceptance Scenarios**:

1. **Given** a run produced by our simulator, **When** it is checked, **Then** every rule that can
   be checked from the files passes, rule 8 is reported as not checked, and the exit code is 0.
2. **Given** a run where a passenger has `ASSIGN` but no `PICKUP` and no retry, **When** it is
   checked, **Then** rule 1 (no lost passenger) fails, naming that request, and the exit code is 1.
3. **Given** runs corrupted to break rules 2, 3, 4, 5, 6, 7 and 9 one at a time, **When** each is
   checked, **Then** the matching rule fails.
4. **Given** rows whose ID is neither a request nor a retry in the D4 form, **When** the run is
   checked, **Then** they are listed as warnings, not violations (D21).
5. **Given** an invalid config or request file, **When** the checker starts, **Then** it exits
   with code 2 and a clear message.

---

### User Story 4 - Randomized runs in the test suite (Priority: P4)

The test suite runs the simulator on many random scenarios (seeds, building sizes, patterns, both
algorithms) and checks the invariants on every run, including reproducibility (rule 8).

**Why this priority**: T2. It finds bugs that hand-written cases miss (feature 005 found the
turning-point bug this way).

**Independent Test**: run the invariant test module; every scenario passes.

**Acceptance Scenarios**:

1. **Given** random scenarios generated from fixed seeds, **When** each is simulated, **Then** the
   checker finds no violations.
2. **Given** any scenario, **When** it is simulated twice, **Then** the outputs are byte-identical
   (rule 8).
3. **Given** the full pipeline `generate` → `algo-server` → `simulate` → `check-run` → `analyze`,
   **When** it is run from the command line, **Then** every step succeeds.

---

### Edge Cases

- An empty run (header only): metrics report 0 passengers and no time statistics; the checker
  passes.
- No `errors.log` given: failed requests are reported as unknown (analysis), and every request
  must be delivered (checker).
- A retry chain whose last attempt failed: one undelivered passenger and one failed request.
- A run that was aborted: the remaining requests have no rows; they are undelivered, and the
  checker reports them under rule 1 unless they are in `errors.log`.
- Rows at the same time in any order (another team's file): the capacity replay applies drop-offs
  before pickups.
- An unknown elevator in `output.csv`: rule 3 fails.
- An unreadable `output.csv` (wrong header, wrong field count, non-numbers): rule 9 fails, and the other rules are not checked. A readable file with a format slip (for example 2 decimals) fails only rule 9.

## Requirements *(mandatory)*

### Functional Requirements

**Metrics (User Story 1)**

- **FR-001**: The tool MUST load a run from a contract config and `output.csv`, plus an optional
  `errors.log`, using the contract reader.
- **FR-002**: Attempts MUST be linked into one journey by the D4 IDs (`R5`, `R5-2`, …).
- **FR-003**: Total time MUST be last `DROPOFF` − first `ASSIGN`; waiting time last `PICKUP` −
  first `ASSIGN`; travel time last `DROPOFF` − last `PICKUP` (D21).
- **FR-004**: Full arrivals MUST be the number of retry attempts; failed requests the number of
  rows in `errors.log`.
- **FR-005**: Journeys without `DROPOFF` MUST be counted as undelivered and left out of the time
  statistics.
- **FR-006**: Each time metric MUST be given as average, 95th percentile (nearest rank) and
  maximum.

**Comparison and charts (User Story 2)**

- **FR-007**: Several runs MUST be comparable in one table with the change in percent relative to
  the first run.
- **FR-008**: The tool MUST warn when the compared runs do not contain the same passengers.
- **FR-009**: The tool MUST save a waiting-time histogram per run and a comparison bar chart as
  PNG images when a chart folder is given (D16).
- **FR-010**: The command MUST be `analyze --config <path> --output <path> [--errors <path>]
  [--compare <output2> [--compare-errors <path>]] [--charts <folder>]`. Exit 0 on success, 2 on
  invalid input.

**Run checker (User Story 3)**

- **FR-011**: The checker MUST check, from the files alone, rules 1–7 and 9 of T2 and report rule 8
  as not checked (D21).
- **FR-012**: Each rule MUST be reported as pass or fail with its violation count and up to 5
  example violations.
- **FR-013**: Unknown IDs MUST be reported as warnings, not violations (D21).
- **FR-014**: Time comparisons MUST allow 0.002 s for rounding to 3 decimals.
- **FR-015**: The command MUST be `check-run --config <path> --requests <path> --output <path>
  [--errors <path>]`. Exit 0 if every checked rule passes, 1 if any fails, 2 on invalid config or
  request file.

**Randomized runs (User Story 4)**

- **FR-016**: The test suite MUST run the simulator on randomized scenarios (seeds, building sizes,
  patterns, both algorithms) and apply the checker to each run; CI uses a small number.
- **FR-017**: The test suite MUST check reproducibility (rule 8) by running scenarios twice.
- **FR-018**: An end-to-end test MUST run the whole pipeline through the command-line tools.

### Key Entities

- **Run**: one config, its rows and its failed requests.
- **Journey**: one passenger, the chain of attempts linked by D4, with its first `ASSIGN` and last
  `PICKUP` and `DROPOFF`.
- **Metrics**: passengers delivered and undelivered, full arrivals, failed requests, and the
  statistics of total, waiting and travel time.
- **Rule result**: rule number and name, status (pass, fail, not checked), violation count and
  examples.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The contract example run gives exactly 19.117 / 2.000 / 17.117 s.
- **SC-002**: Each of rules 1–7 and 9 is shown, by a test, to catch a run broken on purpose.
- **SC-003**: At least 20 randomized scenarios pass all invariants in CI, and more can be run
  locally.
- **SC-004**: Analyzing and checking one hour of `up_peak` (about 1,230 passengers) takes under
  5 seconds each.
- **SC-005**: The charts are written as PNG images that open in any image viewer.

## Assumptions

- The run files follow the contract; retries follow D4 for linking (other teams' differently named
  retries are warnings in the checker, and separate passengers in the analysis).
- The charts use matplotlib (D16), which becomes a dependency of the PC package. The ESP32 does
  not use it.
- Algorithm response time is reported by `simulate`, not by `analyze` (D21).
- Out of scope: the GUI (feature 007) and the conclusions text (it uses this tool's results).
