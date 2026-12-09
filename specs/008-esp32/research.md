# Research: ESP32 Algorithm over WiFi

## R1. A platform-neutral server loop

- **Decision:** `firmware/esp32/server.py` holds the whole server behaviour and uses only what
  MicroPython, its Unix port and CPython share:
  - `open_listener(port, host="0.0.0.0")`: `getaddrinfo`, `SO_REUSEADDR`, `bind`, `listen(1)`.
  - `serve_connection(conn, allocator, log, mem=None)`: blocking `recv(1024)`, `StreamSession.feed`,
    `sendall` of the replies, until `recv` returns `b""` or raises `OSError`. Returns
    `(requests, answered)`.
  - `serve_forever(listener, allocator_factory, log, led=None, mem=None)`: accept, LED on, serve,
    LED back to blinking, repeat. An unexpected error in one connection is logged and the loop goes
    on (FR-004).
  - Every 20 requests it calls `gc.collect()`. Every 100 requests it logs the free memory, if the
    platform has `gc.mem_free` (FR-007).
  - Sockets are blocking with no timeout: the board serves forever and never needs to notice a stop
    request. `TCP_NODELAY` is set only where it exists (MicroPython has no `IPPROTO_TCP`).
- **Rationale:** the logic that matters (lines, replies, counts, a fresh allocator per
  connection, errors) runs and is tested on the PC. Only WiFi and the LED are untested in CI.
- **Alternatives:** reuse `algo_server.TcpAlgorithmServer` on the board. Rejected: it relies on
  `socket.timeout`, `TCP_NODELAY` and `getsockname`, which MicroPython does not have, and on a
  stop flag the board does not need. `asyncio`: more code for one connection at a time.

## R2. Board layer

- **Decision:** `board.py`:
  - `start_access_point(ssid, password)`: `network.WLAN(network.AP_IF)`, active, configured as
    WPA2, waits until active, and returns the address (`192.168.4.1` by default on the ESP32).
    It tries `config(ssid=, key=, security=)` first (MicroPython ≥ 1.20) and falls back to
    `config(essid=, password=, authmode=)` for older builds.
  - `Led(pin)`: `machine.Pin` output, with a `machine.Timer(0)` toggling it every 250 ms while
    waiting. `connected(True)` stops the blinking and keeps it on. `connected(False)` blinks again.
  - `main.py` imports `board` only on the board. `local.py` passes no LED.
- **Rationale:** D12 behaviour with the fewest lines in the untestable part.
- **Alternatives:** station mode on the venue's WiFi. Rejected in D12.

## R3. Memory on the board

- **Decision:** `gc.collect()` every 20 requests, and the free memory printed every 100 requests.
  The shared core is about 28 KB of source. It is compiled to bytecode at import, which fits in the
  ESP32's heap of about 100 KB. If it ever does not, `mpy-cross` can precompile the core (not needed
  now).
- **Rationale:** MicroPython's garbage collector runs on its own when the heap is full, but a
  full collection then can pause for a long time. Small regular collections keep the pauses short,
  which protects check 5's maximum of 2 s.

## R4. Running the firmware on the PC

- **Decision:** `firmware/esp32/local.py [--port N] [--algo NAME]` adds `src` and the firmware
  folder to `sys.path`, prints `listening on 127.0.0.1:N (smart)`, and runs `serve_forever`. It
  parses `sys.argv` by hand, because the MicroPython Unix port has no `argparse`.
- The integration tests start it as a subprocess under `micropython` when it is installed, and
  always under the current CPython. The `micropython` CI job already installs it. The CPython job
  now installs it too, so the full run on the MicroPython build of the loop is tested in CI.
- **Rationale:** a full simulation against the real firmware code is the strongest test possible
  without a board. It is check 4, run on the PC.
- **Known limit:** the Unix port uses double floats. The ESP32 port uses single floats. The
  0.01 tie tolerance covers this (A4, T3), and checks 3 and 4 on the board confirm it.

## R5. The check command

- **Decision:** `tests/hardware/run_checks.py --host H [--port 5000] [--config PATH]
  [--algo smart] [--duration 600] [--long-duration 3600] [--skip-long] [--reports DIR]`.
  - **Reachable?** It connects once first. If that fails, it prints one line and exits with 1.
  - **Check 3:** every vector whose algorithm is the board's and that has no `params`, one
    connection per vector, sent through `TcpAlgorithmLink`. The other vectors are counted as
    skipped, because the board runs one algorithm with default settings.
  - **Check 4:** requests are generated from the config (the config's default pattern,
    `--duration`). The simulation runs once in-process against the same allocator as `algo-server`
    and once over TCP to the board. It passes only if the two `output.csv` files are byte-identical.
  - **Check 5:** from check 4's response times. Pass when the average is < 300 ms and the maximum is
    < 2000 ms.
  - **Check 8:** a run of `--long-duration` seconds of `up_peak` against the board. It passes with
    no failed request and no abort. Free memory is read from the USB log by hand.
  - It prints `✓`/`✗` per check with the numbers, writes `report-YYYYMMDD-HHMMSS.md` with a
    Results Log row, and exits with 0 only if every check passed.
- **Rationale:** the in-process PC run uses the same JSON round trip as the TCP path, so check 4
  needs no second server. The integration test proves that the in-process and TCP runs are equal.

## R6. Upload and flashing

- **Decision:** `scripts/esp32_upload.sh [--dry-run] [--port DEVICE]`:
  - It copies `src/elevator_core/*.py` to `:elevator_core/` and the firmware's `settings.py`,
    `server.py`, `board.py` and `main.py` to `:`, then resets the board.
  - It runs one `mpremote` command chained with `+`. Without `--dry-run`, it stops with a message if
    `mpremote` is missing or no board answers. `local.py`, tests and caches are not copied.
- `pyproject.toml` gets an `esp32` extra with `mpremote` and `esptool`.
- Flashing MicroPython is a one-time step documented in the README: `esptool erase_flash`, then
  `write_flash` of the official ESP32 image.
- **Rationale:** one command, and its file list can be tested without a board.

## R7. What stays manual

- Checks 1, 2, 6 and 7, and the memory reading of check 8, are done by hand, as T5 says.
- The single-float behaviour of the real board is seen only on the board (checks 3 and 4).
