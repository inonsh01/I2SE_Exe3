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
