# Research: Algorithm Server (004)

Decisions taken while planning feature 004. Project-wide decisions are in
[`docs/design/decisions.md`](../../docs/design/decisions.md) (mainly D10, D12, D13, D14). The
protocol pieces from [feature 001](../001-core-foundation/research.md) (R9) are reused unchanged.

---

## R1. Shared per-connection handling: `StreamSession`

- **Decision:** a new class in `elevator_core/protocol.py`:

  ```text
  StreamSession(allocator, on_error=None)
      .feed(chunk: bytes) -> bytes   # encoded replies for the complete lines in chunk (b"" if none)
      .close()                       # reports leftover partial data through on_error
      .requests, .answered           # counters for the connection log
  ```

  It combines the existing `LineBuffer` and `AlgorithmSession`. Nothing in the 001 API changes;
  this is an addition.
- **Rationale:**
  - D14 says `algo_server` and the firmware differ **only in networking**. With `StreamSession`,
    both loops shrink to "recv → `feed` → sendall".
  - The class follows the MicroPython subset and is tested on both runtimes (FR-009, SC-005).
- **Alternatives:**
  - Duplicate the loop in the server and the firmware: two copies could drift apart.
  - Put the loop with sockets in the core: socket APIs differ between CPython and MicroPython, so
    the platform layer would leak into the core.

## R2. Sockets and threading

- **Decision:** blocking sockets with short timeouts, on a single thread:
  - Listener: `SO_REUSEADDR` (so a restarted server can bind at once), `listen(5)`, accept
    timeout 0.2 s.
  - Connection: `TCP_NODELAY`, recv timeout 0.2 s, `recv(4096)`.
  - The timeouts only exist so the loop can notice `stop()`. Otherwise the server just loops.
  - Connections are served one at a time (FR-008). Waiting clients sit in the listen backlog.
- **Why `TCP_NODELAY`:** without it, Nagle's algorithm together with delayed ACKs can hold a
  small reply for about 40 ms on some systems. Each reply is a single short line, so this alone
  could break SC-003.
- **Why one thread:** the contract session is strictly request → reply. The simulator never
  needs two sessions at once, and the ESP32 cannot run threads comfortably anyway.
- **Alternatives:** `socketserver`, `selectors` or `asyncio`. These add machinery for concurrency
  we do not want, and none of them exists on the ESP32.

## R3. Algorithm choice

- **Decision:** `make_allocator(name="smart", use_priority=True, use_capacity=True)` in
  `algo_server`. It returns a **new** allocator on every call (FR-007) and uses
  `elevator_core.allocation.ALGORITHMS`. The switches are passed only to `smart`. The CLI rejects
  them with `nearest`, because silently ignoring a switch would make an experiment measure
  something other than what was asked.
- `wait_scale` and `tie_tolerance` keep their design values (A2, A4). The design CLI does not
  expose them, so neither does this feature.

## R4. Logging

- **Decision:** the server takes a `log` callable (default: print to stdout and flush). Lines:
  - `listening on HOST:PORT (ALGO)`, where ALGO is for example `smart`, `smart, no priority` or
    `nearest`
  - `connection from IP:PORT`
  - `connection from IP:PORT closed: N requests, M answered`
  - `protocol error: …` for each message problem (from `on_error`)
- **Rationale:** one log stream that is easy to read live during a demo. Tests pass a list's
  `append` and inspect it.

## R5. Errors and exit codes

- **Decision:**
  - Option errors: argparse, exit code 2.
  - Unavailable port or address: `algo-server: error: cannot listen on HOST:PORT (reason)`, exit
    code 1.
  - Ctrl+C: closes the listener and any open connection, logs `stopped`, exit code 0.
  - A client error while sending (`ConnectionResetError`, `BrokenPipeError`): the connection is
    closed, and the server keeps listening.

## R6. Testing approach

- **Unit (both runtimes):** `StreamSession` tests go in `tests/unit/core/test_protocol.py`
  (MicroPython style, already listed in `mpy_runner`). They cover splitting, batching, `\r\n`,
  errors, counters and leftovers.
- **Integration (pytest):** `tests/integration/test_algo_server.py` starts `TcpAlgorithmServer` on
  port 0 in a background thread:
  - every shared vector is replayed over a real socket (SC-001);
  - bad lines between good ones (SC-002);
  - 10 reconnects (SC-004);
  - the second client waits for the first (FR-008);
  - reply latency (SC-003).
- **CLI:** call `main` for option errors and a busy port. Run a subprocess with `--port 0` and
  read its first line, then send SIGINT and expect exit code 0.
