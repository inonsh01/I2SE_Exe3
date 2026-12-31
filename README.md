# Smart Elevator Allocation System

Introduction to Software Engineering (OOP/OOD), Exercise 3: end-to-end design of a smart elevator
dispatch system.

Passengers enter their destination floor in advance (**destination dispatch**), and the system
assigns an elevator to every request in real time, minimizing the total passenger time from the
request until arrival at the destination. The project includes a request generator, a
discrete-event simulator with a replay GUI, and the same allocation algorithm running on a PC and
on an **ESP32** microcontroller connected over WiFi.

> **Status:** complete. All design phases and features are implemented, and the
> [conclusions](docs/conclusions.md) are written. The ESP32 passed all eight
> [hardware checks](docs/testing/hardware-checklist.md#results-log) on a real ESP32-S3 board.

**Demo video (38 s):** the simulator on the PC and the algorithm on the real ESP32, over WiFi,
watched live. The panel on the right shows each request, the elevator the board chose, and how
long it took (about 20–40 ms here); 77 requests, none failed. Click the picture to play it.

[![The live view against the ESP32 (click to play)](docs/media/esp32-live-demo.png)](docs/media/esp32-live-demo.mp4)

## Results in short

Full analysis: [`docs/conclusions.md`](docs/conclusions.md). Numbers:
[`docs/results/experiments.md`](docs/results/experiments.md) (1,920 simulations, 10 seeds each).

- **The smart algorithm beats both baselines in all three buildings tested.** At normal loads,
  against the nearest elevator that respects travel direction, passengers spend 5% to 73% longer.
  Against the plain nearest elevator, 28% to 150% longer.
- **The example building is overloaded at its default peak:** about 1,300 requests an hour
  against a capacity of about 700.
- **Choosing by marginal cost (A1) is what makes the difference.** Counting the wait of
  passengers a full elevator leaves behind (A3) also pays off in a building with four elevators,
  but hurts in a small overloaded one. The priority for long waits (A2) is weak on purpose: a
  stronger one made heavy loads worse.
- **E2's express zone leaves floors 1–9 to E1 alone.** Letting E2 stop everywhere would cut
  times by 14–18% at normal loads.

![Smart vs the baselines per pattern](docs/results/patterns.png)

[![tests](https://github.com/inonsh01/I2SE_Exe3/actions/workflows/tests.yml/badge.svg)](https://github.com/inonsh01/I2SE_Exe3/actions/workflows/tests.yml)

---

## How It Works

```
config.json + pattern options ──► Generator ──► requests.csv
config.json + requests.csv ──► Simulator ◄──WiFi / TCP (JSON lines)──► Algorithm (PC or ESP32)
                                   │
                                   ▼
                     output.csv ──► Analysis (metrics, charts) / GUI replay
```

Full component diagram: [architecture §1](docs/design/architecture.md#1-components).

- **Shared class contract:** all files and messages follow the course's shared
  [JSON/CSV contract](contracts/CONTRACT.md), which is never changed
  ([P1](docs/design/decisions.md#guiding-principles)). Any team's algorithm can run on this
  simulator, and vice versa ([P2](docs/design/decisions.md#guiding-principles)).
- **Optimization problem:** minimize the total passenger time, choosing an elevator online for each
  request ([allocation method §1](docs/design/allocation-method.md#1-the-optimization-problem)).
- **Allocation method:** for each request, choose the elevator that adds the least total cost to
  all passengers ([marginal cost, A1](docs/design/decisions.md#a1--choose-by-marginal-cost)), with
  gradually growing priority for passengers who have waited long
  ([A2](docs/design/decisions.md#a2--gradual-priority-for-long-waits)), and counting the extra wait of
  passengers a full elevator leaves behind
  ([A3](docs/design/decisions.md#a3--price-the-passengers-a-full-elevator-leaves-behind)).
  Details: [allocation method §2](docs/design/allocation-method.md#2-the-smart-algorithm).
- **Simulator:** [discrete-event engine](docs/design/decisions.md#d17--simulation-engine-discrete-event)
  with exact [motion](docs/design/decisions.md#d8--motion-model), door and boarding times. It makes
  no decisions: it operates elevators by fixed rules, including
  [LOOK stop ordering](docs/design/decisions.md#d1--stop-ordering), and asks the algorithm which
  elevator serves each request
  ([architecture §5](docs/design/architecture.md#5-simulator-internals-high-level)).
- **Network protocol:** the algorithm is a separate program, a TCP server speaking one JSON
  contract message per line ([D13](docs/design/decisions.md#d13--network-protocol),
  [session diagram](docs/design/architecture.md#4-simulator--algorithm-session-d13)).
- **One algorithm, two targets:** the allocation core is plain Python that runs unchanged on
  CPython and on MicroPython
  ([D11](docs/design/decisions.md#d11--language-python-everywhere),
  [shared core](docs/design/architecture.md#2-the-shared-elevator-core)).

---

## Assignment Items

| # | Item | Where |
|---|---|---|
| 1 | Repository | This repo: [layout](#repository-layout), [Spec Kit specs](specs/), CI |
| 2 | Optimization problem | [Allocation method §1](docs/design/allocation-method.md#1-the-optimization-problem) |
| 3 | High-level design (simulator + ESP32) | [Architecture](docs/design/architecture.md) |
| 4 | Low-level design: classes, public methods, parameters | [Low-level design](docs/design/low-level-design.md) |
| 5 | Allocation method | [Allocation method §2](docs/design/allocation-method.md#2-the-smart-algorithm), [A1–A3](docs/design/decisions.md#a1--choose-by-marginal-cost) |
| 6 | Simulation parameters (JSON, agreed in class) | [Shared contract](contracts/CONTRACT.md), [schema](contracts/elevator-contract.schema.json), [example](contracts/example.config.json) |
| 7 | Time-based request list and its generator | [Contract `requests.csv`](contracts/CONTRACT.md), [`generate`](#generating-requests), [D3](docs/design/decisions.md#d3--request-generator) |
| 8 | Full simulation and allocation GUI | [`simulate`](#running-a-simulation), [`replay`](#replaying-a-run-gui), [`live`](#esp32-demo) |
| 9 | Testing strategy | [Testing strategy](docs/design/testing-strategy.md), [hardware checklist](docs/testing/hardware-checklist.md) |
| 10 | Output: the request list with an allocation and a line per stop, with the elevator id | [Contract `output.csv`](contracts/CONTRACT.md): `ASSIGN`, then `PICKUP` / `DROPOFF` at each stop |
| 11 | Algorithm on an ESP32 over WiFi / BLE | [ESP32 demo](#esp32-demo) (WiFi, [D12](docs/design/decisions.md#d12--esp32-link-wifi-esp32-as-access-point)), [demo video](docs/media/esp32-live-demo.mp4) |
| 12 | Conclusions | [Conclusions](docs/conclusions.md) |

**The assignment's three features:**
- **Destination dispatch:** every request has its destination from the start. The algorithm
  counts the delay an extra stop adds to everyone already assigned, so passengers to the same or
  nearby floors tend to share an elevator
  ([worked example](docs/design/allocation-method.md#3-worked-example)).
- **Sensors and real-time monitoring:** the simulator plays the sensors' role. It reports each
  elevator's floor, queue, persons and estimated load on every change
  ([D9](docs/design/decisions.md#d9--state-reports-elevatorstate),
  [D5](docs/design/decisions.md#d5--capacity)), and the live view shows them as they happen.
  Speed, vibration and door obstruction are not modeled: the shared contract has no field for them.
- **Traffic patterns:** the generator makes up-peak, down-peak, lunch and inter-floor traffic
  ([D3](docs/design/decisions.md#d3--request-generator)). By default the algorithm adapts to the traffic as it
  happens. An option (`algo-server --learn`, [D26](docs/design/decisions.md#d26--learning-the-demand-optional-off-by-default))
  also learns which floors the recent requests came from; its measured gain is small, and most of
  it does not come from the learning
  ([conclusions §6](docs/conclusions.md#learning-where-the-requests-come-from-d26)).
  [Conclusions §1](docs/conclusions.md#1-smart-vs-the-baselines) compares the default algorithm with the baselines in every
  pattern.

---

## Documentation

| Document | Contents | Assignment item |
|---|---|---|
| [`contracts/CONTRACT.md`](contracts/CONTRACT.md) | Shared class contract (unchanged), with the [JSON schema](contracts/elevator-contract.schema.json) and [example config](contracts/example.config.json) | 6, 7, 10 |
| [`docs/design/decisions.md`](docs/design/decisions.md) | Every design decision, with the problem and the reason | All |
| [`docs/design/allocation-method.md`](docs/design/allocation-method.md) | The [optimization problem](docs/design/allocation-method.md#1-the-optimization-problem) and the [allocation method](docs/design/allocation-method.md#2-the-smart-algorithm) | 2, 5 |
| [`docs/design/architecture.md`](docs/design/architecture.md) | [Components](docs/design/architecture.md#1-components), [deployment](docs/design/architecture.md#3-deployment), [protocol session](docs/design/architecture.md#4-simulator--algorithm-session-d13) | 3 |
| [`docs/design/low-level-design.md`](docs/design/low-level-design.md) | Classes, public methods and parameters, class diagrams | 4 |
| [`docs/design/testing-strategy.md`](docs/design/testing-strategy.md) | [Test levels](docs/design/testing-strategy.md#2-test-levels), [invariants](docs/design/testing-strategy.md#25-invariants-t2), [shared vectors](docs/design/testing-strategy.md#23-shared-vectors-t3), [CI](docs/design/testing-strategy.md#continuous-integration-t4) | 9 |
| [`docs/testing/hardware-checklist.md`](docs/testing/hardware-checklist.md) | ESP32 checks before a demo | 11 |
| [`docs/conclusions.md`](docs/conclusions.md) | Results and conclusions, from [experiments](docs/results/experiments.md) made by `scripts/experiments.py` | 12 |
| [`.specify/memory/constitution.md`](.specify/memory/constitution.md) | Project principles (Spec Kit) | |

---

## Repository Layout

Defined in [D14](docs/design/decisions.md#d14--folder-structure). Each package links to its
classes in the low-level design.

| Path | Contents |
|---|---|
| [`contracts/`](contracts/) | Shared class contract (unchanged) |
| [`docs/`](docs/) | Design documents, checklists, [conclusions](docs/conclusions.md) and [experiment results](docs/results/experiments.md) |
| `scripts/` | `test_all.sh` (everything CI runs), `experiments.py` (the numbers behind the conclusions), `smart_variants.py` (how A2 and A3 were chosen, [results](docs/results/smart-variants.md)), `learning_check.py` (whether learning helps, [results](docs/results/learning-check.md)), `buildings/` (two extra buildings for it), `esp32_upload.sh` |
| [`specs/`](specs/) | Spec Kit feature specs: [001 core foundation](specs/001-core-foundation/spec.md), [002 allocation core](specs/002-allocation-core/spec.md), [003 request generator](specs/003-request-generator/spec.md), [004 algorithm server](specs/004-algo-server/spec.md), [005 simulator](specs/005-simulator/spec.md), [006 analysis](specs/006-analysis/spec.md), [007 GUI replay](specs/007-gui/spec.md), [008 ESP32](specs/008-esp32/spec.md), [011 what-if](specs/011-what-if/spec.md), [013 live view](specs/013-live-gui/spec.md) |
| `src/elevator_core/` | Shared by PC and ESP32, MicroPython-compatible: [rules](docs/design/low-level-design.md#11-rules), [allocation](docs/design/low-level-design.md#12-allocation), [protocol](docs/design/low-level-design.md#13-protocol) |
| `src/contract_io/` | [Contract file reading, writing and validation](docs/design/low-level-design.md#4-contract_io-pc) |
| `src/generator/` | [Request generator](docs/design/low-level-design.md#3-generator-pc) |
| `src/simulator/` | [Discrete-event simulator](docs/design/low-level-design.md#2-simulator-pc) |
| `src/algo_server/` | [PC algorithm server](docs/design/low-level-design.md#5-algo_server-pc-and-firmwareesp32-micropython) |
| `src/analysis/` | [Metrics and charts](docs/design/low-level-design.md#6-analysis-pc) |
| `src/gui/` | [pygame replay viewer](docs/design/low-level-design.md#7-gui-pc) |
| `src/live/` | Live view of a run against the ESP32 ([D25](docs/design/decisions.md#d25--live-view)) |
| [`demo/`](demo/) | Example inputs and outputs from real runs, including the run on the ESP32 |
| `firmware/esp32/` | [MicroPython firmware for the ESP32](docs/design/low-level-design.md#5-algo_server-pc-and-firmwareesp32-micropython) |
| `tests/` | Unit, golden, vectors, integration, invariants, hardware ([layout](docs/design/testing-strategy.md#4-test-layout)) |

---

## Usage

```bash
# 1. Generate requests for a building
generate --config contracts/example.config.json --pattern up_peak --duration 3600 --out requests.csv

# 2. Start an algorithm server (smart, or a nearest-elevator baseline)
algo-server --algo smart --port 5000

# 3. Run the simulation against it
simulate --config contracts/example.config.json --requests requests.csv --algo localhost:5000

# 4. Check, analyze and replay the run
check-run --config contracts/example.config.json --requests requests.csv --output output.csv
analyze   --config contracts/example.config.json --output output.csv
replay    --config contracts/example.config.json --output output.csv
```

| Step | Design |
|---|---|
| `generate` | [Traffic patterns and parameters (D3)](docs/design/decisions.md#d3--request-generator) |
| `algo-server` | [Smart algorithm](docs/design/allocation-method.md#2-the-smart-algorithm), [baseline (A5)](docs/design/allocation-method.md#4-the-baselines-nearest-elevator-a5-a6) |
| `simulate` | [Simulator internals](docs/design/architecture.md#5-simulator-internals-high-level), [failures and timeouts (D10)](docs/design/decisions.md#d10--network-latency-and-failures) |
| `check-run` | [Run invariants (T2)](docs/design/testing-strategy.md#25-invariants-t2) |
| `analyze` | [Metrics](docs/design/decisions.md#metrics) |
| `replay` | [GUI replay (D15)](docs/design/decisions.md#d15--gui-replay-from-files), [GUI design](docs/design/architecture.md#6-gui-design-d15-d16-d25) |
| `live` | [Live view of a run against the ESP32 (D25)](docs/design/decisions.md#d25--live-view), [spec](specs/013-live-gui/spec.md) |

### Generating requests

`generate` reads a contract config and writes a contract
`requests.csv`. The same config (including its `seed`) and options always give the same file.

```bash
generate --config contracts/example.config.json --out requests.csv
# wrote 1227 requests to requests.csv (pattern up_peak, 21.6/min, 3600 s, seed 42)
```

| Option | Default | Meaning |
|---|---|---|
| `--config` | (required) | Contract config file. It is validated first. |
| `--duration` | 3600 | Seconds of traffic. Use 300 for a realistic 5-minute peak. |
| `--pattern` | from `building_type` | `up_peak` (office), `down_peak` (residential), `lunch`, or `interfloor` (anything else) |
| `--rate` | from `occupants` | Requests per minute. Default: 12% of occupants per 5 minutes for the peaks, half for `lunch`, a quarter for `interfloor`, 10 without occupants. |
| `--out` | `requests.csv` | Output file. Nothing is written on error, and the exit code is 2. |

It also runs as `python -m generator`. Details: [CLI contract](specs/003-request-generator/contracts/cli.md),
[decisions](specs/003-request-generator/research.md).

### Running the algorithm server

`algo-server` serves elevator assignments over TCP: one
contract JSON message per line, and a reply only to each `Request`
([D13](docs/design/decisions.md#d13--network-protocol)).

```bash
algo-server                                # smart algorithm on 0.0.0.0:5000
algo-server --algo nearest --port 5001     # baseline (A5); stronger one: nearest-direction (A6)
algo-server --no-priority                  # smart without the long-wait priority (A2)
```

| Option | Default | Meaning |
|---|---|---|
| `--host` | `0.0.0.0` | Address to listen on |
| `--port` | 5000 | Port. 0 picks any free port. |
| `--algo` | `smart` | `smart`, `nearest` or `nearest-direction` |
| `--no-priority`, `--no-capacity` | off | Turn off one part of the smart algorithm, for experiments. Rejected with the baselines. |
| `--learn WEIGHT` | 0 | Also weigh where the recent requests came from ([D26](docs/design/decisions.md#d26--learning-the-demand-optional-off-by-default)), e.g. `0.5`. Rejected with the baselines. |

- **Sessions:** it serves one simulator at a time and starts a fresh algorithm for each
  connection.
- **Errors:** a bad message is logged and never ends the session. Stop the server with Ctrl+C.
- **ESP32:** the per-connection handling (`StreamSession` in `elevator_core.protocol`) is shared
  with the ESP32 firmware.

Details: [CLI contract](specs/004-algo-server/contracts/cli.md).

### Running a simulation

`simulate` runs a request file against any contract-compliant
algorithm server, writes `output.csv` (contract §12) and `errors.log`, and prints a summary.

```bash
generate --config contracts/example.config.json --duration 600 --out requests.csv
algo-server --port 5000 &          # or any team's algorithm, or the ESP32 at 192.168.4.1:5000
simulate --config contracts/example.config.json --requests requests.csv --algo localhost:5000
# simulated 276 requests (83 retries), 0 failed, in 0.1 s    <- 193 passengers + 83 retries
# algorithm response time: min 0.1 ms, avg 0.1 ms, max 0.3 ms
# wrote output.csv and errors.log
```

| Option | Default | Meaning |
|---|---|---|
| `--config`, `--requests` | (required) | Contract input files, validated before connecting |
| `--algo` | (required) | `HOST:PORT` of the algorithm server |
| `--out` | `output.csv` | One row per passenger per event (`ASSIGN`, `PICKUP`, `DROPOFF`) |
| `--errors` | `errors.log` | Failed requests: `request_id,time_s,reason` |

- **How it runs:** the simulator is discrete-event (D17). It makes no decisions: elevators follow
  the fixed rules (motion D8, doors and stops D6/D7, LOOK D1, capacity and retries D4/D5, and the
  gap rules in [D20](docs/design/decisions.md#d20--simulator-gap-rules)).
- **Clock:** the simulation clock pauses while waiting for the algorithm, so the same inputs give
  the same `output.csv`.
- **Failures:** a request with no valid answer within 5 s goes to `errors.log`. The run stops after
  10 failures in a row, or more than 50% failures after 20 requests (D10).
- **Exit codes:** 0 completed, 1 cannot connect or aborted, 2 invalid input.

Details: [CLI contract](specs/005-simulator/contracts/cli.md),
[`errors.log` format](specs/005-simulator/contracts/errors-log.md).

### Checking and analyzing a run

`check-run` and `analyze` read only the run's files, so they
also work on another team's output.

```bash
check-run --config contracts/example.config.json --requests requests.csv --output smart.csv --errors smart.log
# PASS  1 no lost passenger ... --  8 reproducible (not checked: needs two runs) ... all checked rules pass
analyze --config contracts/example.config.json --output smart.csv --errors smart.log \
        --compare nearest.csv --compare-errors nearest.log --charts charts
```

- **`check-run`** checks the [nine invariants](docs/design/testing-strategy.md#25-invariants-t2)
  and prints PASS / FAIL per rule with up to 5 examples.
  - Exit codes: 0 when every rule passes, 1 when a rule fails, 2 when the config or request file
    is invalid.
  - Rule 8 (reproducible) needs two runs, so the test suite checks it instead.
  - IDs it cannot link are warnings, not failures
    ([D21](docs/design/decisions.md#d21--analysis-and-run-checker-gap-rules)).
- **`analyze`** gives the [metrics](docs/design/decisions.md#metrics) as average, p95 and max.
  - Retries (`R5`, `R5-2`, …) count as one passenger. Passengers never delivered are counted
    separately (D21).
  - `--compare` adds a second run and the change in %.
  - `--charts` saves a waiting-time histogram per run and a comparison bar chart (PNG).

The same 10 minutes of `up_peak` (193 passengers, example building), smart vs nearest:

| Metric | Smart | Nearest | Change |
|---|---|---|---|
| Total time, avg | 198.4 s | 819.2 s | +313% |
| Total time, p95 | 478.2 s | 1,874.0 s | +292% |
| Waiting, avg | 142.1 s | 742.2 s | +422% |
| Full arrivals | 76 | 506 | +566% |

The building is overloaded at this rate. The smart algorithm avoids most full arrivals because it
chooses by marginal cost, not because it counts passengers left behind
([conclusions §2–3](docs/conclusions.md#2-the-buildings-capacity)).

### Replaying a run (GUI)

`replay` plays a finished run from its files like a video, so
it also works on another team's `output.csv`
([D15](docs/design/decisions.md#d15--gui-replay-from-files)).

```bash
replay --config contracts/example.config.json --output smart.csv                       # one run
replay --config contracts/example.config.json --output smart.csv --compare nearest.csv # side by side
replay --config contracts/example.config.json --output smart.csv --compare nearest.csv --screenshot frame.png --at 300
```

![Smart vs nearest at t = 320 s](docs/media/replay-compare.png)

- **The building** is drawn as a cut-away: floors above the ground, basements below it, windows,
  and a roof with the machine room the cables hang from.
- **Each cabin** is drawn at its exact position, rebuilt from the motion model between the stops
  in `output.csv`. It shows persons / `max_persons` (red when full), and its doors slide open at a
  stop.
- **Above each shaft** there is a display like the one over real elevator doors: the current
  floor, an arrow while moving, and the floors the elevator stops at. Floors it does not stop at
  have no landing door, and its shaft is shaded there.
- **People** queue in the lobby of their floor, with `+N` when the lobby is full. A passenger who
  met a full car keeps waiting until the retry picks them up
  ([D22](docs/design/decisions.md#d22--replay-gap-rules)).
- **The panel** shows delivered / total, waiting now, and the average waiting time so far.
- **Keys:** Space play/pause · ←/→ ±10 s (Shift ±60 s) · ↑/↓ speed (0.5×–100×) · Home or R restart ·
  click the bar to seek · Esc quit.
- `--screenshot` saves one frame without a window. The images here were made with it.

### ESP32 demo

The smart algorithm runs on an ESP32 (MicroPython) and talks to the simulator over WiFi, exactly
like the PC algorithm server: only the address changes
([D11](docs/design/decisions.md#d11--language-python-everywhere),
[D12](docs/design/decisions.md#d12--esp32-link-wifi-esp32-as-access-point),
[D23](docs/design/decisions.md#d23--firmware-gap-rules)).

**Demo (about 2 minutes):**

1. Power the ESP32 (USB or a power bank). The LED blinks **red** when it is ready.
2. Connect the PC to the WiFi network `Elevator-ESP32` (password `elevator123`). The LED blinks
   **blue**. The PC has no internet while it is on this network.
3. Run the simulator against the board. The LED is **green** during the run, blinks green for 3 s
   when it ends, then blinks blue again.

```bash
simulate --config contracts/example.config.json --requests requests.csv --algo 192.168.4.1:5000 --out esp32.csv
```

The result is the same `output.csv` the PC algorithm gives for the same inputs (hardware check 4,
measured on the board before the algorithm's last change; since then checked with the same firmware
loop on MicroPython on the PC).
On our board a reply took 90 ms on average over WiFi ([results](docs/conclusions.md#5-speed-and-the-esp32)).

**Watching it live** ([video](docs/media/esp32-live-demo.mp4)): `live` runs the same simulation, paced so you can follow it (×10 by
default), and shows the building next to a panel of the board's decisions: each request, the
elevator the board chose, and how long it took
([D25](docs/design/decisions.md#d25--live-view)). It takes the same options as `simulate`, plus
`--speed`, and writes the same files.

```bash
live --config contracts/example.config.json --requests requests.csv --algo 192.168.4.1:5000 --out esp32.csv
```

- **Keys:** Space pause/resume · ↑/↓ speed · Esc quit (the run stops, the files so far are kept).
- **The clock holds while the board decides**, as in the simulator. Light traffic looks smoothest,
  for example `generate --pattern up_peak --rate 9`.
- `--screenshot frame.png --at T` runs without pacing or a window and saves one frame. This one is
  a run against the firmware's server on the PC (`micropython firmware/esp32/local.py`):

![Live view at t = 200 s](docs/media/live-pc.png)

**One-time setup of a board:**

1. Install the tools: `pip install -e ".[esp32]"` (`esptool` and `mpremote`).
2. Find the chip: `esptool chip-id` prints it (`ESP32-S3` or `ESP32`).
3. Download the official MicroPython **1.29** image for that chip from micropython.org:
   `ESP32_GENERIC_S3` for an ESP32-S3 (the standard build, not `SPIRAM_OCT`), `ESP32_GENERIC` for a
   classic ESP32. The firmware is tested on MicroPython 1.26 (CI) to 1.29 (development machine and
   our board). The board prints its version as the first log line.
4. **The board will be wiped.** If it is borrowed or has a program you need, back it up first and
   write it back when you are done (`<port>` is shown by `ls /dev/cu.usb*` on a Mac):

   ```bash
   esptool --port <port> read-flash 0 ALL board-backup.bin
   ```

   ```bash
   esptool --port <port> write-flash 0 board-backup.bin
   ```

5. Flash MicroPython once, with the board on USB. For an ESP32-S3 the image goes to address `0`:

   ```bash
   esptool --chip esp32s3 erase-flash
   ```

   ```bash
   esptool --chip esp32s3 write-flash 0 ESP32_GENERIC_S3-<date>-v1.29.0.bin
   ```

   For a classic ESP32, use `--chip esp32`, and write the image to `0x1000` instead of `0`.
6. Set the LED in `firmware/esp32/settings.py` if your board is not the ESP32-S3-Zero type we
   used (a color LED on pin 21 that takes red before green). For a classic ESP32 DevKit:
   `LED_PIN = 2`, `LED_RGB = False`.

7. Upload the shared core and the firmware. Repeat this after every code change.
   `--dry-run` lists the files without a board.

   ```bash
   scripts/esp32_upload.sh
   ```

8. Watch the board's log (start-up line, connections, free memory) with `mpremote repl`.

**Checks before a demo:** follow the [hardware checklist](docs/testing/hardware-checklist.md). Its
automated part is one command (with the PC on `Elevator-ESP32`):

```bash
python tests/hardware/run_checks.py --host 192.168.4.1
```

**Without a board:** the same firmware server runs on the PC, and CI tests it like this:

```bash
micropython firmware/esp32/local.py --port 5055
```

Then use `--algo 127.0.0.1:5055` in `simulate`, or `--host 127.0.0.1 --port 5055` in
`run_checks.py`.

---

## Testing

Developed test-first ([T1](docs/design/decisions.md#t1--test-driven-development)). CI (GitHub
Actions, [`tests.yml`](.github/workflows/tests.yml)) runs the test suite on CPython and the shared
core on MicroPython on every push, every pull request to `main`, and on manual request
([T4](docs/design/decisions.md#t4--continuous-integration)). Full strategy:
[`testing-strategy.md`](docs/design/testing-strategy.md).

### Development setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
brew install micropython          # macOS (Ubuntu: sudo apt-get install micropython)
```

### Running the tests

```bash
scripts/test_all.sh                         # everything CI runs
pytest                                      # all CPython tests, including the vectors
micropython tests/mpy_runner.py             # shared-core unit tests on MicroPython
micropython tests/vectors/run_vectors.py    # shared allocation vectors on MicroPython
```

The [shared vectors](tests/vectors/README.md) are fixed scenarios (contract messages in, expected
responses out) that prove the PC and the ESP32 make identical decisions.

The firmware's server loop is tested on the PC, under MicroPython and CPython: a full simulation
against it must give the same `output.csv` as the PC algorithm. The real board is checked with:

```bash
python tests/hardware/run_checks.py --host 192.168.4.1    # ESP32 checks 3, 4, 5, 8
```

---

## Tech Stack

| Technology | Used for | Decision |
|---|---|---|
| Python (CPython) | Simulator, generator, GUI, analysis, PC algorithm server | [D11](docs/design/decisions.md#d11--language-python-everywhere) |
| MicroPython | Algorithm on the ESP32 | [D11](docs/design/decisions.md#d11--language-python-everywhere) |
| WiFi (ESP32 access point) | PC ↔ ESP32 link | [D12](docs/design/decisions.md#d12--esp32-link-wifi-esp32-as-access-point) |
| TCP, JSON lines | Simulator ↔ algorithm protocol | [D13](docs/design/decisions.md#d13--network-protocol) |
| pygame, matplotlib | Replay GUI, metric charts | [D16](docs/design/decisions.md#d16--gui-technology) |
| pytest, GitHub Actions | Tests and CI | [T1](docs/design/decisions.md#t1--test-driven-development), [T4](docs/design/decisions.md#t4--continuous-integration) |
| [Spec Kit](https://github.com/github/spec-kit) | Spec-driven development workflow | [constitution](.specify/memory/constitution.md) |
