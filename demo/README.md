# Demo runs

Example inputs and outputs from real runs, so they can be opened without running anything.
Every file here can be made again with the commands below: the seed is fixed (42), so running
them again writes the same bytes, except for the board's run (see below).

| File | What it is |
|---|---|
| `requests.csv` | 193 requests, up_peak, 10 minutes (the generator's defaults for the example building) |
| `smart.csv`, `smart.log` | The smart algorithm on `requests.csv`, from the PC algorithm server |
| `nearest.csv`, `nearest.log` | The nearest-elevator baseline on the same requests |
| `live-requests.csv` | 77 requests, up_peak at 9 per minute: a light load for the live view |
| `esp32-live.csv`, `esp32-live.log` | The live run against the **real ESP32-S3**, over its WiFi (2026-12-21) |

`esp32-live.csv` was recorded on the board with the smart algorithm of that day. It was byte-identical to
the PC's run of the same version, and `check-run` passes on it. The algorithm has changed since
([A2](../docs/design/decisions.md#a2--gradual-priority-for-long-waits),
[A3](../docs/design/decisions.md#a3--price-the-passengers-a-full-elevator-leaves-behind)), so running
it again gives a different file. All `.log` files have no failed requests (header only).

## Commands

Smart vs nearest (two algorithm servers on the PC; port 5000 is taken by AirPlay on macOS):

```bash
generate --config contracts/example.config.json --duration 600 --out demo/requests.csv
algo-server --port 5003 --algo smart &
algo-server --port 5004 --algo nearest &
simulate --config contracts/example.config.json --requests demo/requests.csv --algo 127.0.0.1:5003 --out demo/smart.csv --errors demo/smart.log
simulate --config contracts/example.config.json --requests demo/requests.csv --algo 127.0.0.1:5004 --out demo/nearest.csv --errors demo/nearest.log
replay --config contracts/example.config.json --output demo/smart.csv --compare demo/nearest.csv
```

The live run on the board (PC connected to the `Elevator-ESP32` WiFi, see the
[ESP32 demo](../README.md#esp32-demo)):

```bash
generate --config contracts/example.config.json --pattern up_peak --rate 9 --duration 600 --out demo/live-requests.csv
live --config contracts/example.config.json --requests demo/live-requests.csv --algo 192.168.4.1:5000 --out demo/esp32-live.csv --errors demo/esp32-live.log
```
