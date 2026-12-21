# ESP32 Hardware Checklist

Run before every demo and after every code upload to the board. See
[`testing-strategy.md`](../design/testing-strategy.md) §2.6 and decisions D10, D12 and T5.

**One-time setup:** flash MicroPython **1.29** on the ESP32 (README, ESP32 demo; the firmware is
tested on 1.26 to 1.29), then upload the shared
core and the firmware with `scripts/esp32_upload.sh`. Repeat the upload after every code change.

**Automated checks (3, 4, 5, 8):** connect the PC to `Elevator-ESP32`, then run

```bash
python tests/hardware/run_checks.py --host 192.168.4.1
```

It prints ✓ or ✗ per check and saves a report in `tests/hardware/reports/` with a ready row for
the Results Log below. Checks 1, 2, 6 and 7 are manual. View the board's log with `mpremote repl`.

To try the script without a board, run the firmware on the PC (`micropython
firmware/esp32/local.py --port 5055`) and use `--host 127.0.0.1 --port 5055`.

---

## Checks

| # | Check | How | Pass when | Mode |
|---|---|---|---|---|
| 1 | **Boot** | Power the board (USB or power bank) | LED blinks within a few seconds (red on the S3-Zero's color LED; blue once the PC joins the WiFi, green during a run) | Manual |
| 2 | **Network** | Look for WiFi networks on the PC | `Elevator-ESP32` is visible and the PC connects (password `elevator123`) | Manual |
| 3 | **Vectors over WiFi** | Script sends every shared vector to `192.168.4.1:5000` | All vectors pass | Automated |
| 4 | **Full run identical to PC** | Same config and requests, once against `algo_server` on the PC and once against the ESP32 | The two `output.csv` files are identical | Automated |
| 5 | **Response time** | Measured during check 4 | Average **< 300 ms**, maximum **< 2 s** (timeout is 5 s) | Automated |
| 6 | **Disconnect mid-run** | Unplug the board during a run | Failures go to `errors.log`. After 10 in a row the simulator stops with a clear message (D10). | Manual |
| 7 | **Reconnect** | Plug the board back in and start a new run | The new run works normally | Manual |
| 8 | **Long run** | One simulated hour of `up_peak` (about 7,000 requests with the example building, a few real minutes) | No crash, no failures. Free memory, printed over USB every 100 requests (view with `mpremote`), stays stable. | Automated (+ memory read manually) |

**Why check 4 matters most:** the core code and the inputs are identical, so every decision, and
therefore the whole `output.csv`, must be identical. One check proves that the code on the board,
the network link and the protocol all work, and that the ESP32 runs the same algorithm
(assignment item 11).

**Why the response-time margin:** WiFi usually adds 5–20 ms with occasional spikes over 100 ms,
MicroPython computation under heavy load can take tens of ms, and garbage collection can pause for
hundreds of ms. The targets leave room for a busy board while staying far below the 5 s timeout.

---

## Results Log

| Date | Firmware commit | MicroPython (first log line) | 1 | 2 | 3 | 4 | 5 (avg / max ms) | 6 | 7 | 8 (free memory start → end) | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-21 | 58c0298 (LED: 012) | micropython 1.29.0 on esp32 (ESP32-S3) | ✓ | ✓ | ✓ 7/7 | ✓ 276 requests identical | ✓ 89.9 / 508.7 | ✓ | ✓ | ✓ 7,059 requests, 0 failed, 559 s; 2,030 KB → 2,038 KB (lowest 2,022 KB) | ESP32-S3-Zero type board. First long run stopped when the board was unplugged mid-run; that served as checks 6 and 7. LED on pin 21 found during this session (feature 012). [Report](../results/hardware/report-2026-12-21.md) |
