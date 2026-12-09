# tests/integration

Tests where several components run together over real TCP on localhost
([testing strategy §2.4](../../docs/design/testing-strategy.md#24-integration-tests)).

| File | What it covers |
|---|---|
| `server_fixtures.py` | `running_server` (a `TcpAlgorithmServer` on a free port in a background thread) and `LineClient` (a JSON-lines test client) |
| `test_pipeline.py` | Feature 006: `generate` → `algo-server` → `simulate` → `check-run` → `analyze` through the command-line tools, both algorithms |
| `test_simulate_tcp.py` | Feature 005: TCP runs byte-identical to in-process runs, late replies (timeouts never reused), wrong elevators, a disconnecting server, address parsing, one hour of `up_peak` timing |
| `test_algo_server.py` | Feature 004: every shared vector replayed over a socket, split and batched messages, bad lines, unanswerable requests, disconnects, a fresh allocator per connection, one client at a time, reply latency |

Every server binds port 0, so tests never clash over ports.
