# Research: Request Generator (003)

Decisions taken while planning feature 003. Project-wide decisions are in
[`docs/design/decisions.md`](../../docs/design/decisions.md) (mainly D3). The packaging and test
conventions from [feature 001](../001-core-foundation/research.md) still apply.

---

## R1. Package and entry point

- **Decision:** a PC-only package `src/generator/` with these modules:
  - `patterns.py`: the traffic patterns and the trip picker
  - `generator.py`: `RequestGenerator` and the default rules
  - `cli.py`: argument parsing and the summary line
  - `__main__.py`: so `python -m generator` also works

  `pyproject.toml` adds the console script `generate = "generator.cli:main"`.
- **Rationale:** this matches the folder layout (D14) and low-level-design §3. A console script gives
  exactly the command in D3 (`generate --config …`).
- **Not shared with the ESP32:** the generator never runs on the board, so it may use `argparse`
  and `math`, and it reuses `contract_io` for reading and writing.

## R2. Randomness that is identical on every Python version

- **Decision:**
  - Use one `random.Random(config["seed"])`, and call only `rng.random()` on it.
  - Exponential gaps: `-math.log(1.0 - u) / rate_per_s`.
  - Choosing from a list: `items[int(u * len(items))]`.
  - Choosing a trip kind: walk the cumulative shares against one `u`.
- **Rationale:**
  - `random.random()` (Mersenne Twister) gives the same sequence for the same integer seed on every
    CPython version.
  - Helpers such as `choice`, `randrange` and `choices` have changed between versions (for example,
    `randrange` changed in Python 3.12). Our machines run 3.12 in CI and newer locally, so using
    those helpers could break SC-002 across machines.
- **Alternatives:** `rng.expovariate` and `rng.choice`. Their output is equivalent today, but nothing
  guarantees it stays that way.

## R3. Arrival times and IDs

- **Decision:**
  1. Start at `t = 0`, then repeatedly add an exponential gap. Stop as soon as `t > duration`
     (FR-006, FR-011).
  2. Round each time to 3 decimals as it is produced (D18).
  3. If a rounded time is not later than the previous one, use the previous time + 0.001.
  4. IDs are `R1 … Rn` in that order.
- **Why step 3:** the contract sorts equal times by `request_id` **as a string**, and as strings
  `"R10" < "R9"`. If two consecutive rounded times were equal, the reader would reject the file, or
  the IDs would come out of order (FR-004). Shifting by one millisecond is far below anything that
  matters to elevators.
- **Check:** this only happens when two arrivals fall within the same millisecond. Even at 1,000
  requests per minute that is rare, and the shift keeps the times strictly increasing.

## R4. Trip mixes and valid pairs

- **Decision:**
  1. Precompute the set of **valid pairs**: `(a, b)` with `a ≠ b` where some elevator serves both
     (contract §13 rule 6). Build three candidate lists from it:
     - **from lobby:** valid `(lobby, f)`
     - **to lobby:** valid `(f, lobby)`
     - **between floors:** valid `(a, b)` with neither floor the lobby
  2. Each pattern is a table of trip kinds and shares (D3):

     | Pattern | from lobby | between floors | to lobby | any pair |
     |---|---|---|---|---|
     | `up_peak` | 0.85 | 0.10 | 0.05 | |
     | `down_peak` | 0.05 | 0.10 | 0.85 | |
     | `lunch` | 0.40 | 0.20 | 0.40 | |
     | `interfloor` | | | | 1.00 (all valid pairs) |

  3. To draw a trip, pick a kind by its share, then pick a pair uniformly from that kind's list.
  4. If a kind's list is empty (for example, no elevator links the lobby with any other floor),
     remove it and renormalize the remaining shares. If all lists are empty, raise an error with a
     clear message.
- **Rationale:** drawing from a list of pairs that are valid by construction is the same as
  "draw again until valid" (FR-010), but it never loops and is easy to test.
- **Lobby (FR-009):** `metadata.lobby_floor` if present. Otherwise floor 0 if it is a building
  floor. Otherwise the lowest building floor.

## R5. Default pattern and rate

- **Decision:**
  - `pattern_for(building_type)`: `office` → `up_peak`, `residential` → `down_peak`, anything else
    → `interfloor`.
  - `default_rate(pattern, occupants)`:
    - peaks: `0.12 × occupants / 5` per minute
    - `lunch`: half of that
    - `interfloor`: a quarter
    - no `occupants` (missing, or 0): 10 per minute. A count of 0 is allowed by the contract,
      but it would give a rate of 0 and an empty file, so it is treated as missing.
  - The rate stays constant for the whole duration and is not capped by occupants (clarification,
    D3).
- **Check:** with 900 occupants, the peak rate is 21.6/min, so 3,600 s gives about 1,296 requests.

## R6. Command line and errors

- **Decision:** `argparse` with:
  - `--config` (required)
  - `--duration` (float, default 3600, must be ≥ 0)
  - `--pattern` (one of the four)
  - `--rate` (float, must be > 0)
  - `--out` (default `requests.csv`)

  Order of work:
  1. Validate the options.
  2. Load and validate the config with `contract_io.load_config`.
  3. Generate.
  4. Write with `contract_io.write_requests`.
  5. Print a single summary line, for example
     `wrote 1296 requests to requests.csv (pattern up_peak, 21.6/min, 3600 s, seed 42)`.

  On any error, print `generate: error: <message>` to stderr and exit with code 2. Because writing
  happens only after everything succeeds, no file is written on error (FR-015).
- **Rationale:** `argparse` already reports bad option values this way. Contract errors reuse the
  messages from feature 001.

## R7. Testing approach

- **Decision:** pytest only, since this is PC code. The tests are deterministic, because every test
  uses a fixed seed:
  - **Statistical checks** (SC-003, SC-004): generate a large list (rate 100/min over 3,600 s gives
    about 6,000 requests) and check the shares and the count against fixed tolerances. A fixed seed
    makes the test stable, and the tolerances leave margin for a different seed.
  - **Byte-identical check** (SC-002): run the CLI twice into temporary files and compare the bytes.
  - **Contract check** (SC-001): every generated file goes through `contract_io.read_requests`.
  - **Performance check** (SC-005): one hour of peak traffic on the example config in under 2 s.
