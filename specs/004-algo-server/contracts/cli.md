# Interface Contract: `algo-server` command

```text
algo-server [--host HOST] [--port PORT] [--algo smart|nearest] [--no-priority] [--no-capacity]
```

| Option | Default | Notes |
|---|---|---|
| `--host` | `0.0.0.0` | all interfaces |
| `--port` | 5000 | 0 = pick a free port |
| `--algo` | `smart` | or `nearest` (baseline, A5) |
| `--no-priority` | off | smart only: turn off the wait² term (A2) |
| `--no-capacity` | off | smart only: do not exclude elevators predicted full (A3) |

**Output** (stdout, one line each):

```text
listening on 0.0.0.0:5000 (smart)
connection from 127.0.0.1:53122
protocol error: no elevator serves both floor 1 and floor 9
connection from 127.0.0.1:53122 closed: 40 requests, 39 answered
stopped
```

**Exit codes:**
- 0: stopped with Ctrl+C.
- 1: cannot listen on the address (message `algo-server: error: cannot listen on …`).
- 2: invalid options, including `--no-priority`/`--no-capacity` with `--algo nearest`.

Also runnable as `python -m algo_server …`.
