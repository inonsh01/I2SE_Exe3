# Data Model: Request Generator (003)

Inputs and outputs are contract data (P1): a `SimulationConfig` in, and `Request` rows written to
`requests.csv`. The classes below are internal to the generator.

## TrafficPattern (`generator.patterns`)

| Field | Type | Notes |
|---|---|---|
| `name` | `"up_peak"` / `"down_peak"` / `"lunch"` / `"interfloor"` | |
| `shares` | list of `(kind, share)` | kinds: `"from_lobby"`, `"between"`, `"to_lobby"`, `"any"`. Shares sum to 1 (research R4) |

- **Behavior:** `pick_trip(u_kind, u_pair, trips) → (src, dst)`. It takes two uniform numbers and a
  `TripTable`, so it holds no randomness of its own.
- **Registry:** `PATTERNS = {name: TrafficPattern}` and `pattern_for(building_type)`.

## TripTable (`generator.patterns`)

| Field | Type | Notes |
|---|---|---|
| `lobby` | int | rule in research R4 |
| `from_lobby`, `to_lobby`, `between`, `any` | list of `(src, dst)` | valid pairs only (contract §13 rule 6), sorted for determinism |

- **Built from:** the config. **Fails** with a clear error if `any` is empty.

## RequestGenerator (`generator.generator`)

| Field | Type | Notes |
|---|---|---|
| `config` | dict | validated contract config |
| `pattern` | `TrafficPattern` | default `pattern_for(building_type)` |
| `duration_s` | float ≥ 0 | default 3600 |
| `rate_per_min` | float > 0 | default `default_rate(pattern, occupants)` |

- **Behavior:** `generate() → list of Request dicts` with `R1…Rn`, strictly increasing 3-decimal
  times in `[0, duration]` (research R3).
- **Randomness:** a single `random.Random(config["seed"])`, using only `random()` (research R2).
