"""Charts for the report, saved as PNG (D16, research R3). Only this module imports matplotlib.

Colors: the validated reference categorical palette (slot 1 blue, slot 2 orange, ...) in fixed
order, so a run keeps its color across charts; values are labeled on the bars because orange is
below 3:1 contrast on white.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from analysis.metrics import TIME_METRICS, Metrics  # noqa: E402

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK_2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SIZE, DPI = (8, 4.5), 120


def _style(ax):
    ax.set_facecolor("white")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_2)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _save(fig, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)
    return path


def wait_histogram(run, path, color=SERIES[0]):
    """Waiting time of delivered passengers, 30 bins, average and p95 marked."""
    waits = [j.waiting for j in run.journeys if j.delivered]
    fig, ax = plt.subplots(figsize=SIZE)
    _style(ax)
    ax.set_title("Waiting time: %s (%d passengers)" % (run.name, len(waits)), color=INK, loc="left")
    ax.set_xlabel("waiting time (s)", color=INK_2)
    ax.set_ylabel("passengers", color=INK_2)
    if waits:
        ax.hist(waits, bins=30, color=color, edgecolor="white", linewidth=1)
        m = Metrics.compute(run).waiting
        for value, label, style in ((m.avg, "avg %.1f s", "-"), (m.p95, "p95 %.1f s", "--")):
            ax.axvline(value, color=INK, linewidth=1.2, linestyle=style)
            ax.annotate(label % value, (value, 1), xycoords=("data", "axes fraction"),
                        xytext=(4, -12), textcoords="offset points", color=INK, fontsize=9)
    else:
        ax.text(0.5, 0.5, "no delivered passengers", transform=ax.transAxes, ha="center",
                color=INK_2)
    fig.tight_layout()
    return _save(fig, path)


def compare_bars(runs, path):
    """Average and p95 of each time metric, one bar group per metric, one color per run."""
    groups = [("%s %s" % (label, part), attr, part)
              for attr, label in TIME_METRICS for part in ("avg", "p95")]
    metrics = {name: Metrics.compute(run) for name, run in runs.items()}
    fig, ax = plt.subplots(figsize=SIZE)
    _style(ax)
    ax.set_title("Passenger times by run", color=INK, loc="left")
    ax.set_ylabel("seconds", color=INK_2)
    n = len(runs)
    width = 0.8 / max(n, 1)
    for k, (name, m) in enumerate(metrics.items()):
        xs = [g + (k - (n - 1) / 2) * width for g in range(len(groups))]
        ys = [getattr(getattr(m, attr), part) if getattr(m, attr) else 0.0
              for _, attr, part in groups]
        bars = ax.bar(xs, ys, width=width * 0.92, color=SERIES[k % len(SERIES)], label=name)
        ax.bar_label(bars, fmt="%.0f", fontsize=8, color=INK, padding=2)
    ax.set_xticks(range(len(groups)), [g[0] for g in groups], color=INK_2)
    ax.legend(frameon=False, labelcolor=INK_2)
    fig.tight_layout()
    return _save(fig, path)
