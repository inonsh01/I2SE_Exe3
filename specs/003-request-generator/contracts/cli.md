# Interface Contract: `generate` command

```text
generate --config PATH [--duration SECONDS] [--pattern up_peak|down_peak|lunch|interfloor]
         [--rate PER_MINUTE] [--out PATH]
```

| Option | Default | Valid values |
|---|---|---|
| `--config` | (required) | a contract config file (validated, feature 001) |
| `--duration` | 3600 | number ≥ 0 |
| `--pattern` | from `metadata.building_type` | one of the four names |
| `--rate` | from `occupants` and the pattern | number > 0 |
| `--out` | `requests.csv` | writable path |

**Success:** the file is written, a one-line summary goes to stdout, and the exit code is 0.

```text
wrote 1296 requests to requests.csv (pattern up_peak, 21.6/min, 3600 s, seed 42)
```

**Failure:** `generate: error: <message naming the option or the contract problem>` goes to
stderr, the exit code is 2, and no file is written.

Also runnable as `python -m generator …`.
