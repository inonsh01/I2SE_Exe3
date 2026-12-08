# Interface Contract: `generator` package (library use)

```text
generator.patterns:
    PATTERNS: dict[str, TrafficPattern]          # up_peak, down_peak, lunch, interfloor
    pattern_for(building_type: str | None) -> TrafficPattern
    lobby_floor(config: dict) -> int
    class TripTable:  TripTable(config)          # raises ValueError if no valid pair exists
    class TrafficPattern:  .name, .shares, .pick_trip(u_kind, u_pair, trips) -> (src, dst)

generator.generator:
    default_rate(pattern: TrafficPattern, occupants: int | None) -> float      # per minute
    class RequestGenerator:
        RequestGenerator(config, pattern=None, duration_s=3600, rate_per_min=None)
        .pattern, .rate_per_min, .duration_s
        .generate() -> list[dict]                # contract Request dicts, R1..Rn, sorted

generator.cli:
    main(argv: list[str] | None = None) -> int   # console script `generate`
```

**Guarantees:** the same config (including `seed`) and the same arguments always give the same
list. Every request satisfies contract §13 rule 6.
