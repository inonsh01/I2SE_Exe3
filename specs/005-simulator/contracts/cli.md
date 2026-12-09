# Interface Contract: `simulate` command

```text
simulate --config PATH --requests PATH --algo HOST:PORT [--out output.csv] [--errors errors.log]
```

| Option | Default | Notes |
|---|---|---|
| `--config` | (required) | contract config, validated (feature 001) |
| `--requests` | (required) | contract `requests.csv`, validated against the config |
| `--algo` | (required) | address of any contract-compliant algorithm server (D13) |
| `--out` | `output.csv` | contract §12 |
| `--errors` | `errors.log` | CSV `request_id,time_s,reason` (D20) |

**Output** (stdout):

```text
simulated 1227 requests (14 retries), 0 failed, in 2.1 s
algorithm response time: min 0.3 ms, avg 0.6 ms, max 4.1 ms
wrote output.csv and errors.log
```

**Exit codes:**
- 0: the run completed.
- 1: cannot connect (`simulate: error: cannot connect to HOST:PORT …`), or the run was aborted
  (`simulate: error: run aborted: 10 consecutive failed requests`, or
  `… more than 50% of requests failed`).
- 2: invalid options or input files, reported before connecting.

Also runnable as `python -m simulator …`.
