# Interface Contract: `simulator` package (library use)

```text
simulator.simulation:
    class Simulation:
        Simulation(config, requests, link, output_path, errors_path)
        .run() -> SimulationResult          # sends the config first; closes nothing it did not open
    class SimulationResult: requests, retries, failed, latencies_ms, aborted, wall_s
        .summary_lines() -> list[str]

simulator.links:
    class AlgorithmLink:                    # interface
        .send_config(config) / .send_state(state) / .request(req) -> dict | None / .close()
        .last_error: str | None             # reason for the last None
        .latencies_ms: list[float]
    class TcpAlgorithmLink(AlgorithmLink):  TcpAlgorithmLink(host, port, timeout_s=5.0)
        # raises ConnectionError (OSError) if it cannot connect
    class InProcessAlgorithmLink(AlgorithmLink):  InProcessAlgorithmLink(allocator)   # tests only
    parse_address("host:port") -> (host, port)    # ValueError if malformed

simulator.cli:
    main(argv: list[str] | None = None) -> int    # console script `simulate`
```

**Guarantees:**
- The same config, requests and algorithm give a byte-identical `output.csv`.
- Only contract messages are sent.
- `elevator_core.allocation` is never imported by `simulator`.
