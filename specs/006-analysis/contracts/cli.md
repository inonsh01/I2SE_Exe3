# Contract: `analyze` and `check-run` commands

## `analyze`

```
analyze --config <path> --output <path> [--errors <path>]
        [--compare <output2> [--compare-errors <path>]] [--charts <folder>]
```

One run:

```
run: output.csv (205 passengers)
delivered 205, undelivered 0, full arrivals 64, failed 0
metric          avg       p95       max
total time   95.412   212.300   260.118
waiting      61.020   180.500   230.004
travel       34.392    60.117    71.250
```

With `--compare` the table has one column per run and a `change` column (second run vs the
first, in %), e.g. `+35.2%`. If the passengers differ, the first line is
`warning: the runs do not contain the same passengers`.

`failed` shows `unknown` when no errors file is given.

With `--charts DIR` it also prints `wrote DIR/<label>-wait.png` per run and
`wrote DIR/compare.png` when comparing.

Exit codes: 0 done, 2 invalid options or files (message on stderr: `analyze: error: …`).

## `check-run`

```
check-run --config <path> --requests <path> --output <path> [--errors <path>]
```

```
PASS  1 no lost passenger
FAIL  2 time order (1)
        R7: PICKUP 12.000 before ASSIGN 13.500
PASS  3 right floors
...
--    8 reproducible (not checked: needs two runs)
PASS  9 format
warning: 2 rows of unknown passengers (X1)
1 rule failed
```

Exit codes: 0 every checked rule passes, 1 at least one fails, 2 invalid config or request file.
