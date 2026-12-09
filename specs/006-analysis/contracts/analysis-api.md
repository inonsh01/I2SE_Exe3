# Contract: `analysis` Python API

```python
from analysis import RunData, Metrics, compare, check_run

run = RunData.load("config.json", "output.csv", "errors.log")   # errors optional
m = Metrics.compute(run)              # m.total.avg, m.waiting.p95, m.full_arrivals, ...
rows = compare({"smart": run, "nearest": other})   # list of (metric, [values], [change %])
same = same_passengers([run, other])               # bool

from analysis.charts import wait_histogram, compare_bars   # imports matplotlib
wait_histogram(run, "charts/smart-wait.png")
compare_bars({"smart": run, "nearest": other}, "charts/compare.png")

report = check_run(config, requests, "output.csv", "errors.log")  # errors optional
report.ok; report.results[0].status; report.warnings
```

- `RunData.load` raises `contract_io.ContractError` for invalid files.
- `check_run` never raises for a bad `output.csv`. That case is a rule 9 failure.
