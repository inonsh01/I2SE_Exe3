# Interface Contract: shared vectors (`tests/vectors/*.json`)

A vector is a fixed scenario that any contract-compliant algorithm can be checked against (T3).

```json
{
  "name": "smart-capacity-excluded",
  "description": "E1 is closer but predicted full at floor 3; E2 is chosen.",
  "algorithm": "smart",
  "params": {"use_capacity": true},
  "messages": [
    {"seed": 1, "building": {"name": "V", "floors": {"min": 0, "max": 10}, "elevators": ["..."]}},
    {"elevator_id": "E1", "time_s": 10, "floor": 2, "queue": [5], "persons": 13},
    {"elevator_id": "E2", "time_s": 10, "floor": 9, "queue": [], "persons": 0},
    {"request_id": "R7", "time_s": 10, "src": 3, "dst": 8}
  ],
  "expected": [{"request_id": "R7", "elevator_id": "E2"}]
}
```

**Rules**
- `messages` contains only contract messages, and the first one is the config. Every message must
  be valid under the contract schema. A pytest check validates each vector with `contract_io`.
- `expected` lists one `Response` per `Request`, in order.
- File names are `<algorithm>-<topic>.json`, plus `recorded-<algorithm>-<n>.json` for recorded
  scenarios.
- **Runner output:** one line per vector, either `PASS <name>` or
  `FAIL <name>: request <id> expected <E> got <E'>`. The exit code is non-zero on any failure.
