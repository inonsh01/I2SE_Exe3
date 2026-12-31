"""Experiments behind the conclusions (assignment item 12, testing-strategy §2).

    python scripts/experiments.py [--seeds 5] [--out docs/results]

Every run is a full simulation through the real simulator, with the algorithm in-process (the
same JSON round trip as algo-server), measured with the analysis package. Each cell is the mean
over several seeds: the seed changes both the requests and the boarding times. Writes
experiments.md (tables), experiments.csv (every run) and charts (PNG). About a minute.
"""
import argparse
import copy
import csv
import json
import os
import statistics
import sys
import tempfile
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from analysis.charts import AXIS, DPI, GRID, INK, INK_2, SERIES  # noqa: E402
from analysis.metrics import Metrics  # noqa: E402
from analysis.run import RunData  # noqa: E402
from contract_io import load_config  # noqa: E402
from elevator_core.allocation import (DirectionalNearestAllocator,  # noqa: E402
                                      NearestAllocator, SmartAllocator)
from elevator_core.rules import floors_from_contract  # noqa: E402
from generator import PATTERNS, RequestGenerator  # noqa: E402
from simulator.links import InProcessAlgorithmLink  # noqa: E402
from simulator.simulation import Simulation  # noqa: E402
from whatif.allocator import ReassigningSmart  # noqa: E402
from whatif.simulation import WhatIfSimulation  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "contracts", "example.config.json")
DURATION_S = 600  # 10 minutes of requests; the run goes on until everyone is delivered
SEEDS = [42, 1, 2, 3, 4, 5, 6, 7, 8, 9]
COMPARED = ("smart", "nearest-direction", "nearest")  # smart against both baselines
# Other buildings, where every elevator stops everywhere: (name, file, main pattern, rates /min)
BUILDINGS = os.path.join(ROOT, "scripts", "buildings")
OTHER_BUILDINGS = (
    ("example", CONFIG, "up_peak", (3, 6, 9)),
    ("residential", os.path.join(BUILDINGS, "residential.json"), "down_peak", (3, 6, 9, 12, 15)),
    ("office, 4 elevators", os.path.join(BUILDINGS, "office-4.json"), "up_peak",
     (9, 15, 21.6, 27, 33)),
)

ALGORITHMS = {
    "smart": lambda: SmartAllocator(),
    "nearest": lambda: NearestAllocator(),
    "nearest-direction": lambda: DirectionalNearestAllocator(),
    "smart, no priority": lambda: SmartAllocator(use_priority=False),
    "smart, no capacity": lambda: SmartAllocator(use_capacity=False),
    "smart, neither": lambda: SmartAllocator(use_priority=False, use_capacity=False),
    "prefer restricted 15 s": lambda: SmartAllocator(prefer_restricted_s=15),
    "prefer restricted 30 s": lambda: SmartAllocator(prefer_restricted_s=30),
    "prefer restricted 60 s": lambda: SmartAllocator(prefer_restricted_s=60),
    "learn 0.5": lambda: SmartAllocator(learn_weight=0.5),
    "learn 1": lambda: SmartAllocator(learn_weight=1),
    "learn 2": lambda: SmartAllocator(learn_weight=2),
}

# Beyond the contract (D24): in-process what-if runs with the smart algorithm
WHAT_IF = {
    "what-if: park": {"park": True},
    "what-if: reassign": {"reassign": True},
    "what-if: park + reassign": {"park": True, "reassign": True},
}


def all_floors(config):
    """What-if: E2 stops at every floor (the contract is unchanged; only this config differs)."""
    config = copy.deepcopy(config)
    for elevator in config["building"]["elevators"]:
        elevator["floors"] = dict(config["building"]["floors"])
    return config


def run_once(config, pattern, rate, algorithm, folder):
    """One simulation; returns a dict of measured values."""
    requests = RequestGenerator(config, pattern=PATTERNS[pattern], duration_s=DURATION_S,
                                rate_per_min=rate).generate()
    config_path = os.path.join(folder, "config.json")
    with open(config_path, "w") as f:
        json.dump(config, f)
    out, errors = os.path.join(folder, "output.csv"), os.path.join(folder, "errors.log")
    if algorithm in WHAT_IF:
        sim = WhatIfSimulation(config, requests, ReassigningSmart(), out, errors,
                               **WHAT_IF[algorithm])
        link = sim.link
    else:
        link = InProcessAlgorithmLink(ALGORITHMS[algorithm]())
        sim = Simulation(config, requests, link, out, errors)
    result = sim.run()
    m = Metrics.compute(RunData.load(config_path, out, errors))
    rows = list(csv.DictReader(open(out)))
    single, shared = split_wait(config, requests, rows)
    end = max(float(r["time_s"]) for r in rows) if rows else 0.0
    return {"passengers": m.passengers, "delivered": m.delivered, "full_arrivals": m.full_arrivals,
            "failed": m.failed or 0, "total_avg": m.total.avg, "total_p95": m.total.p95,
            "total_max": m.total.max, "wait_avg": m.waiting.avg, "wait_p95": m.waiting.p95,
            "travel_avg": m.travel.avg, "last_dropoff_s": end,
            "response_ms_avg": statistics.mean(link.latencies_ms),
            "response_ms_max": max(link.latencies_ms), "aborted": bool(result.aborted),
            "wait_avg_single": single, "wait_avg_shared": shared,
            "moves": getattr(result, "moves", 0),
            "parking_trips": getattr(result, "parking_trips", 0)}


def split_wait(config, requests, rows):
    """Average wait (request to first pickup, retries included) of passengers whose trip only one
    elevator serves, and of those several elevators serve."""
    serving = [floors_from_contract(e["floors"]) for e in config["building"]["elevators"]]
    pickup = {}
    for r in rows:
        original = r["request_id"].split("-")[0]
        if r["event"] == "PICKUP" and original not in pickup:
            pickup[original] = float(r["time_s"])
    single, shared = [], []
    for q in requests:
        if q["request_id"] not in pickup:
            continue
        n = sum(1 for f in serving if q["src"] in f and q["dst"] in f)
        (single if n == 1 else shared).append(pickup[q["request_id"]] - q["time_s"])
    return (statistics.mean(single) if single else 0.0, statistics.mean(shared) if shared else 0.0)


class Experiments:
    def __init__(self, seeds, folder):
        self.seeds, self.folder, self.rows = seeds, folder, []
        self.cache = {}

    def runs(self, experiment, building, pattern, rate, algorithm):
        """The per-seed runs of one cell; a cell shared by several sections runs once."""
        key = (building, pattern, rate, algorithm)
        if key not in self.cache:
            self.cache[key] = self._run_cell(experiment, building, pattern, rate, algorithm)
        return self.cache[key]

    def cell(self, experiment, building, pattern, rate, algorithm):
        """Mean of each value over the seeds."""
        runs = self.runs(experiment, building, pattern, rate, algorithm)
        keys = [k for k, v in runs[0].items() if isinstance(v, (int, float)) and k != "seed"]
        mean = {k: statistics.mean(r[k] for r in runs) for k in keys}
        mean["total_avg_sd"] = statistics.stdev(r["total_avg"] for r in runs) if len(runs) > 1 else 0
        return mean

    def better_in(self, pattern, rate, algorithm, reference="smart", building="example"):
        """'k/n': in how many seeds `algorithm` had a lower average total time than `reference`."""
        mine = self.runs("", building, pattern, rate, algorithm)
        ref = self.runs("", building, pattern, rate, reference)
        wins = sum(1 for a, b in zip(mine, ref) if a["total_avg"] < b["total_avg"] - 1e-9)
        return "%d/%d" % (wins, len(mine))

    def _run_cell(self, experiment, building, pattern, rate, algorithm):
        paths = {name: path for name, path, _, _ in OTHER_BUILDINGS}
        base = load_config(paths.get(building, CONFIG))
        runs = []
        for seed in self.seeds:
            config = copy.deepcopy(base)
            config["seed"] = seed
            if building == "E2 all floors":
                config = all_floors(config)
            values = run_once(config, pattern, rate, algorithm, self.folder)
            values.update(experiment=experiment, building=building, pattern=pattern,
                          rate=rate if rate is not None else "default", algorithm=algorithm,
                          seed=seed)
            self.rows.append(values)
            runs.append(values)
        return runs


def default_rate(pattern):
    config = load_config(CONFIG)
    return RequestGenerator(config, pattern=PATTERNS[pattern]).rate_per_min


def fmt(value, digits=1):
    return "{:,.{}f}".format(value, digits)


def change(value, base):
    return "%+.0f%%" % (100.0 * (value - base) / base) if base >= 1 else "-"


# --- charts -----------------------------------------------------------------------------------

def _style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_2)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def chart_patterns(results, path):
    patterns = list(results)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    _style(ax)
    width = 0.27
    for i, algo in enumerate(COMPARED):
        xs = [p + (i - 1) * (width + 0.02) for p in range(len(patterns))]
        values = [results[p][algo]["total_avg"] for p in patterns]
        bars = ax.bar(xs, values, width, color=SERIES[i], label=algo)
        for bar, value in zip(bars, values):
            ax.annotate(fmt(value, 0), (bar.get_x() + bar.get_width() / 2, value),
                        xytext=(0, 3), textcoords="offset points", ha="center", color=INK,
                        fontsize=9)
    ax.set_xticks(range(len(patterns)), patterns)
    ax.set_ylabel("average total time (s)", color=INK_2)
    ax.set_title("Smart vs the two baselines, 10 minutes at the default rate", color=INK, loc="left")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)


def chart_load(sweep, rates, path):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    _style(ax)
    for i, algo in enumerate(COMPARED):
        values = [sweep[r][algo]["total_avg"] for r in rates]
        ax.plot(rates, values, color=SERIES[i], linewidth=2, marker="o", markersize=8,
                markeredgecolor="white", markeredgewidth=2, label=algo)
        ax.annotate(algo, (rates[-1], values[-1]), xytext=(6, 0), textcoords="offset points",
                    va="center", color=INK, fontsize=9)
    ax.set_xlabel("requests per minute (up_peak)", color=INK_2)
    ax.set_ylabel("average total time (s)", color=INK_2)
    ax.set_title("Load sweep: where the building saturates", color=INK, loc="left")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)


# --- report -----------------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", type=int, default=5, help="seeds per cell (default 5, max 10)")
    parser.add_argument("--out", default=os.path.join(ROOT, "docs", "results"))
    args = parser.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    start = time.monotonic()
    work = tempfile.mkdtemp(prefix="experiments-")
    ex = Experiments(SEEDS[:args.seeds], work)
    md = ["# Experiments", "",
          "Generated by `python scripts/experiments.py --seeds %d`. Example building "
          "(`contracts/example.config.json`) except in section 7, %d minutes of requests per run, each cell the mean "
          "of %d seeds (seeds %s). Times in seconds." % (
              args.seeds, DURATION_S // 60, args.seeds, ", ".join(map(str, ex.seeds))), ""]

    # 1. smart vs nearest, every pattern, default rate
    patterns = ["up_peak", "down_peak", "lunch", "interfloor"]
    main_results = {}
    md += ["## 1. Smart vs the baselines, every pattern (default rate)", "",
           "| Pattern | Rate /min | Passengers | Algorithm | Total avg | Total p95 | Waiting avg "
           "| Travel avg | Full arrivals | Last drop-off | Response ms avg / max |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for p in patterns:
        main_results[p] = {}
        for algo in COMPARED:
            r = ex.cell("patterns", "example", p, None, algo)
            main_results[p][algo] = r
            md.append("| %s | %s | %s | %s | %s ± %s | %s | %s | %s | %s | %s | %s / %s |" % (
                p, fmt(default_rate(p)), fmt(r["passengers"], 0), algo, fmt(r["total_avg"]),
                fmt(r["total_avg_sd"]), fmt(r["total_p95"]), fmt(r["wait_avg"]),
                fmt(r["travel_avg"]), fmt(r["full_arrivals"], 0), fmt(r["last_dropoff_s"], 0),
                fmt(r["response_ms_avg"], 2), fmt(r["response_ms_max"], 2)))
    md += ["", "| Pattern | Baseline vs smart | Total avg | Waiting avg | Full arrivals |",
           "|---|---|---|---|---|"]
    for p in patterns:
        smart = main_results[p]["smart"]
        for algo in COMPARED[1:]:
            base = main_results[p][algo]
            md.append("| %s | %s | %s | %s | %s |" % (
                p, algo, change(base["total_avg"], smart["total_avg"]),
                change(base["wait_avg"], smart["wait_avg"]),
                change(base["full_arrivals"], smart["full_arrivals"])))
    chart_patterns(main_results, os.path.join(args.out, "patterns.png"))
    md += ["", "![Smart vs the baselines per pattern](patterns.png)", ""]

    # 2. load sweep
    rates = [3, 6, 9, 12, 15, 18, 21.6]
    sweep = {}
    md += ["## 2. Load sweep (up_peak)", "",
           "| Rate /min | Passengers / hour | "
           + " | ".join("%s total avg | %s full arrivals" % (a, a) for a in COMPARED) + " |",
           "|---|---|" + "---|---|" * len(COMPARED)]
    for rate in rates:
        sweep[rate] = {a: ex.cell("load", "example", "up_peak", rate, a) for a in COMPARED}
        cells = ["%s | %s" % (fmt(sweep[rate][a]["total_avg"]),
                              fmt(sweep[rate][a]["full_arrivals"], 0)) for a in COMPARED]
        md.append("| %s | %s | %s |" % (fmt(rate), fmt(rate * 60, 0), " | ".join(cells)))
    chart_load(sweep, rates, os.path.join(args.out, "load.png"))
    md += ["", "![Load sweep](load.png)", ""]

    # 3. ablation of the two smart features
    md += ["## 3. The smart algorithm's two features (A2 priority, A3 capacity)", "",
           "| Pattern | Rate /min | Variant | Total avg | Total p95 | Total max | Waiting avg "
           "| Full arrivals |", "|---|---|---|---|---|---|---|---|"]
    for p, rate in (("up_peak", None), ("up_peak", 9), ("down_peak", None), ("lunch", None),
                    ("interfloor", None)):
        for algo in ("smart", "smart, no priority", "smart, no capacity", "smart, neither",
                     "nearest-direction", "nearest"):
            r = ex.cell("ablation", "example", p, rate, algo)
            md.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
                p, fmt(rate if rate else default_rate(p)), algo, fmt(r["total_avg"]),
                fmt(r["total_p95"]), fmt(r["total_max"]), fmt(r["wait_avg"]),
                fmt(r["full_arrivals"], 0)))
    md.append("")

    # 4. what-if: E2 serves every floor
    md += ["## 4. What if E2 stopped at every floor? (config change only)", "",
           "| Pattern | Rate /min | Building | Algorithm | Total avg | Waiting avg | Full arrivals "
           "| Last drop-off |", "|---|---|---|---|---|---|---|---|"]
    for p, rate in (("up_peak", None), ("up_peak", 9), ("lunch", None)):
        for building in ("example", "E2 all floors"):
            for algo in COMPARED:
                r = ex.cell("what-if", building, p, rate, algo)
                md.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    p, fmt(rate if rate else default_rate(p)), building, algo,
                    fmt(r["total_avg"]), fmt(r["wait_avg"]), fmt(r["full_arrivals"], 0),
                    fmt(r["last_dropoff_s"], 0)))
    md.append("")

    # 5 and 6: can it be better? (D24)
    loads = [("up_peak", 9), ("up_peak", None), ("down_peak", None), ("lunch", None),
             ("interfloor", None)]

    def section(title, intro, variants, extra=None):
        out = [title, "", intro, "",
               "| Pattern | Rate /min | Variant | Total avg | Waiting avg | Total max | Full arrivals "
               "| vs smart | Better than smart in |" + (" %s |" % extra[0] if extra else ""),
               "|---|---|---|---|---|---|---|---|---|" + ("---|" if extra else "")]
        for p, rate in loads:
            base = ex.cell("can it be better", "example", p, rate, "smart")
            for algo in ["smart"] + variants:
                r = ex.cell("can it be better", "example", p, rate, algo)
                row = "| %s | %s | %s | %s ± %s | %s | %s | %s | %s | %s |" % (
                    p, fmt(rate if rate else default_rate(p)), algo, fmt(r["total_avg"]),
                    fmt(r["total_avg_sd"]), fmt(r["wait_avg"]), fmt(r["total_max"]),
                    fmt(r["full_arrivals"], 0),
                    "-" if algo == "smart" else change(r["total_avg"], base["total_avg"]),
                    "-" if algo == "smart" else ex.better_in(p, rate, algo))
                if extra:
                    row += " %s |" % extra[1](r)
                out.append(row)
        return out + [""]

    md += section("## 5. Prefer the restricted elevator (fits the contract)",
                  "When the restricted E2 costs at most the margin more than the cheapest, it is "
                  "chosen, which keeps E1 (all floors) free (`prefer_restricted_s`, D24).",
                  ["prefer restricted 15 s", "prefer restricted 30 s", "prefer restricted 60 s"])
    md += ["Waiting time split by who can serve the trip: *only E1* (floors -2 to 9, E1 alone "
           "serves them) and *both* (floors 0 and 10-20).", "",
           "| Pattern | Rate /min | Variant | Wait, only E1 | Wait, both |", "|---|---|---|---|---|"]
    for p, rate in loads[1:3]:
        for algo in ("smart", "prefer restricted 30 s", "prefer restricted 60 s"):
            r = ex.cell("can it be better", "example", p, rate, algo)
            md.append("| %s | %s | %s | %s | %s |" % (p, fmt(rate if rate else default_rate(p)), algo,
                                                    fmt(r["wait_avg_single"]), fmt(r["wait_avg_shared"])))
    md.append("")
    md += section("## 6. Beyond the contract: reassignment and parking (what-if)",
                  "In-process only (D24). *Park*: an empty elevator goes to the lobby unless another "
                  "is there. *Reassign*: at every request the 10 longest-waiting movable passengers "
                  "are reconsidered and moved if that saves more than 5 s.",
                  ["what-if: park", "what-if: reassign", "what-if: park + reassign"],
                  extra=("Moves / parking trips per run",
                         lambda r: "%s / %s" % (fmt(r["moves"]), fmt(r["parking_trips"]))))

    # 7. other buildings
    variants = ("smart", "smart, no priority", "smart, no capacity", "smart, neither",
                "nearest-direction", "nearest")
    md += ["## 7. Other buildings", "",
           "Each building at rising loads of its main pattern. A load is *normal* when the smart "
           "algorithm has on average less than one full arrival per run.", "",
           "| Building | Pattern | Rate /min | Variant | Total avg | Total max | Full arrivals "
           "| vs smart | Seeds with full arrivals |", "|---|---|---|---|---|---|---|---|---|"]
    for name, _, pattern, building_rates in OTHER_BUILDINGS:
        for rate in building_rates:
            base = ex.cell("buildings", name, pattern, rate, "smart")
            for algo in variants:
                r = ex.cell("buildings", name, pattern, rate, algo)
                runs = ex.runs("buildings", name, pattern, rate, algo)
                md.append("| %s | %s | %s | %s | %s | %s | %s | %s | %d/%d |" % (
                    name, pattern, fmt(rate), algo, fmt(r["total_avg"]), fmt(r["total_max"]),
                    fmt(r["full_arrivals"]),
                    "-" if algo == "smart" else change(r["total_avg"], base["total_avg"]),
                    sum(1 for run in runs if run["full_arrivals"]), len(runs)))
    md.append("")

    # 8. learning where the requests come from (D26)
    md += ["## 8. Learning the demand (`learn_weight`, D26)", "",
           "The smart algorithm also weighs how long the next request would wait, predicted from "
           "the floors of the last 5 minutes' requests.", "",
           "| Building | Pattern | Rate /min | Variant | Total avg | Total max | Full arrivals "
           "| vs smart | Better than smart in |", "|---|---|---|---|---|---|---|---|---|"]
    for name, _, pattern, building_rates in OTHER_BUILDINGS:
        for rate in building_rates:
            base = ex.cell("buildings", name, pattern, rate, "smart")
            for algo in ("learn 0.5", "learn 1", "learn 2"):
                r = ex.cell("learning", name, pattern, rate, algo)
                md.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    name, pattern, fmt(rate), algo, fmt(r["total_avg"]), fmt(r["total_max"]),
                    fmt(r["full_arrivals"]), change(r["total_avg"], base["total_avg"]),
                    ex.better_in(pattern, rate, algo, building=name)))
    md.append("")

    md.append("%d simulations in %.0f s." % (len(ex.rows), time.monotonic() - start))
    with open(os.path.join(args.out, "experiments.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    with open(os.path.join(args.out, "experiments.csv"), "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(ex.rows[0]))
        writer.writeheader()
        writer.writerows(ex.rows)
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
