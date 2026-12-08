# Interface Contract: `contract_io` (PC only)

Reads, writes and validates the class contract files. Uses `jsonschema` and `csv`. Never imported by
`elevator_core`.

---

```text
class ContractError(Exception)
    message names the offending element (key path, elevator id, floor, row number or request id)
    and the rule broken (FR-003)

load_config(path) -> dict
    1. parse JSON
    2. validate against contracts/elevator-contract.schema.json (Draft 2020-12)
    3. contract §13 rules 1, 2, 3, 4, 5, 7
    returns the config dict unchanged (contract shape); raises ContractError

check_config(config: dict) -> None      # steps 2-3 on an in-memory dict

REQUESTS_HEADER = ["request_id", "time_s", "src", "dst"]
read_requests(path, config: dict) -> list[dict]
    exact header; types; sorted by (time_s, request_id); unique request_id; rule 6 per row
check_request(request: dict, config: dict) -> str | None
    rule 6 on one request; returns the reason or None (also used by the generator)
write_requests(path, requests: list[dict]) -> None
    sorts by (time_s, request_id); times with 3 decimals

OUTPUT_HEADER = ["request_id", "time_s", "src", "dst", "elevator_id", "event", "floor"]
EVENTS = ("ASSIGN", "PICKUP", "DROPOFF")
class OutputCsvWriter:
    OutputCsvWriter(path)                   # writes header on open
    .write_row(request_id, time_s, src, dst, elevator_id, event, floor) -> None
    .close() -> None                        # also usable as a context manager
read_output(path) -> list[dict]             # exact header; event in EVENTS

validate_response(response: dict, request: dict, config: dict) -> None
    rule 8: elevator exists and serves both src and dst; raises ContractError
```

**Message examples**

| Broken rule | Example message |
|---|---|
| Unknown key | `building.elevators[0]: unknown key 'speed'` |
| Rule 1 | `building.elevators: duplicate elevator id 'E1'` |
| Rule 2 | `elevator 'E2': floor 25 is not a building floor` |
| Rule 3 | `elevator 'E2': initial_floor 5 is not one of its floors` |
| Rule 4 | `building.floors: max (-3) is less than min (2)` |
| Rule 5 | `elevator 'E1': boarding_time_s.min (2.0) is greater than mean (1.2)` |
| Rule 6 | `requests.csv row 7 (R6): no elevator serves both floor 3 and floor 15` |
| Rule 7 | `metadata.lobby_floor 30 is not a building floor` |
| Rule 8 | `response R4: elevator 'E2' does not serve src floor 3` |
| Sorting | `requests.csv row 12 (R11): time 40.100 is earlier than previous row (41.000)` |
