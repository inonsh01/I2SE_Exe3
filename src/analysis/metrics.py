"""Passenger metrics (Metrics, D21) and run comparison (research R2, R7)."""
import math

TIME_METRICS = (("total", "total time"), ("waiting", "waiting"), ("travel", "travel"))


class Stat:
    """Average, 95th percentile (nearest rank) and maximum."""

    def __init__(self, avg, p95, max_):
        self.avg, self.p95, self.max = avg, p95, max_

    @classmethod
    def of(cls, values):
        if not values:
            return None
        ordered = sorted(values)
        rank = math.ceil(0.95 * len(ordered))
        return cls(sum(ordered) / len(ordered), ordered[rank - 1], ordered[-1])


class Metrics:
    def __init__(self, passengers, delivered, full_arrivals, failed, total, waiting, travel):
        self.passengers = passengers
        self.delivered = delivered
        self.undelivered = passengers - delivered
        self.full_arrivals = full_arrivals
        self.failed = failed
        self.total, self.waiting, self.travel = total, waiting, travel

    @classmethod
    def compute(cls, run):
        done = [j for j in run.journeys if j.delivered]
        retries = sum(1 for j in run.journeys for a in j.attempts if a.number >= 2)
        failed = None if run.errors is None else len(run.errors)
        return cls(len(run.journeys), len(done), retries, failed,
                   Stat.of([j.total for j in done]),
                   Stat.of([j.waiting for j in done]),
                   Stat.of([j.travel for j in done]))

    def counts_line(self):
        failed = "unknown" if self.failed is None else self.failed
        return "delivered %d, undelivered %d, full arrivals %d, failed %s" % (
            self.delivered, self.undelivered, self.full_arrivals, failed)


def _cell(value):
    return "%10.3f" % value if value is not None else "%10s" % "-"


def format_metrics(metrics, name):
    lines = ["run: %s (%d passengers)" % (name, metrics.passengers), metrics.counts_line()]
    if metrics.total is None:
        lines.append("no delivered passengers")
        return "\n".join(lines)
    lines.append("%-12s%10s%10s%10s" % ("metric", "avg", "p95", "max"))
    for attr, label in TIME_METRICS:
        s = getattr(metrics, attr)
        lines.append("%-12s%s%s%s" % (label, _cell(s.avg), _cell(s.p95), _cell(s.max)))
    return "\n".join(lines)


# --- Comparison (research R7) -------------------------------------------------------------

COUNTS = (("passengers", "passengers"), ("delivered", "delivered"),
          ("undelivered", "undelivered"), ("full arrivals", "full_arrivals"),
          ("failed", "failed"))


def _metric_rows(metrics):
    """(name, value) pairs: counts as int (failed may be None), times as float or None."""
    rows = [(name, getattr(metrics, attr)) for name, attr in COUNTS]
    for attr, label in TIME_METRICS:
        s = getattr(metrics, attr)
        for part in ("avg", "p95", "max"):
            rows.append(("%s %s" % (label, part), getattr(s, part) if s else None))
    return rows


def _change(value, base):
    if value is None or base in (None, 0):
        return None
    return 100.0 * (value - base) / base


def compare(runs):
    """runs: {label: RunData} -> [(metric, [value per run], [change % vs first, per later run])]."""
    columns = [_metric_rows(Metrics.compute(run)) for run in runs.values()]
    table = []
    for i, (name, _) in enumerate(columns[0]):
        values = [col[i][1] for col in columns]
        table.append((name, values, [_change(v, values[0]) for v in values[1:]]))
    return table


def same_passengers(runs):
    """True if every run has the same (passenger, src, dst) set."""
    sets = [{(j.passenger_id, j.src, j.dst) for j in run.journeys} for run in runs]
    return all(s == sets[0] for s in sets[1:])


def _value(v):
    if v is None:
        return "-"
    return "%d" % v if isinstance(v, int) else "%.3f" % v


def format_comparison(runs):
    labels = list(runs)
    changes = ["change"] if len(labels) == 2 else ["change %s" % l for l in labels[1:]]
    width = max(12, *(len(l) + 2 for l in labels + changes))
    head = "%-20s" % "metric" + "".join("%*s" % (width, h) for h in labels + changes)
    lines = [head]
    for name, values, deltas in compare(runs):
        cells = [_value(v) for v in values]
        cells += ["-" if d is None else "%+.1f%%" % d for d in deltas]
        lines.append("%-20s" % name + "".join("%*s" % (width, c) for c in cells))
    return "\n".join(lines)
