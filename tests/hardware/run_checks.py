"""Automated ESP32 hardware checks 3, 4, 5 and 8 (T5, D23, 008 research R5).

    python tests/hardware/run_checks.py --host 192.168.4.1

Connect the PC to the board's WiFi network `Elevator-ESP32` first. Prints ✓ or ✗ per check with
the measured numbers, saves a dated report (with a row for the Results Log in
docs/testing/hardware-checklist.md), and exits with 0 only if every check that ran passed.
Checks 1, 2, 6 and 7 are manual.
"""
import argparse
import glob
import json
import os
import socket
import subprocess
import sys
import time

from contract_io import load_config, write_requests
from elevator_core.allocation import ALGORITHMS
from elevator_core.protocol import CONFIG, REQUEST, STATE, classify
from generator import PATTERNS, RequestGenerator
from simulator.links import InProcessAlgorithmLink, TcpAlgorithmLink
from simulator.simulation import Simulation

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VECTORS = os.path.join(ROOT, "tests", "vectors")
AVERAGE_LIMIT_MS = 300.0  # T5
MAX_LIMIT_MS = 2000.0


class Check:
    def __init__(self, number, name, passed, detail):
        self.number, self.name, self.passed, self.detail = number, name, passed, detail

    @property
    def mark(self):
        return {True: "✓", False: "✗", None: "-"}[self.passed]

    def line(self):
        return "%s %d %s: %s" % (self.mark, self.number, self.name, self.detail)


def _parser():
    parser = argparse.ArgumentParser(prog="run_checks",
                                     description="Automated ESP32 hardware checks 3, 4, 5 and 8.")
    parser.add_argument("--host", required=True, help="board address, normally 192.168.4.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--config", default=os.path.join(ROOT, "contracts", "example.config.json"),
                        help="building for checks 4 and 8")
    parser.add_argument("--algo", choices=sorted(ALGORITHMS), default="smart",
                        help="the algorithm the board runs (default smart)")
    parser.add_argument("--duration", type=float, default=600.0,
                        help="seconds of requests for check 4 (default 600)")
    parser.add_argument("--long-duration", type=float, default=3600.0,
                        help="seconds of up_peak for check 8 (default 3600)")
    parser.add_argument("--skip-long", action="store_true", help="skip check 8")
    parser.add_argument("--reports", default=os.path.join(ROOT, "tests", "hardware", "reports"),
                        help="folder for the report and the run files")
    return parser


# --- check 3 ----------------------------------------------------------------------------------

def _send_vector(vector, host, port):
    """Send one vector over TCP; return the list of replies (None where none came)."""
    link = TcpAlgorithmLink(host, port)
    replies = []
    try:
        for msg in vector["messages"]:
            kind = classify(msg)
            if kind == CONFIG:
                link.send_config(msg)
            elif kind == STATE:
                link.send_state(msg)
            elif kind == REQUEST:
                replies.append(link.request(msg))
    finally:
        link.close()
    return replies


def check_vectors(host, port, algo):
    passed, failed, skipped, problems = 0, 0, 0, []
    for path in sorted(glob.glob(os.path.join(VECTORS, "*.json"))):
        with open(path) as f:
            vector = json.load(f)
        if vector["algorithm"] != algo or vector.get("params"):
            skipped += 1
            continue
        if _send_vector(vector, host, port) == vector["expected"]:
            passed += 1
        else:
            failed += 1
            problems.append(vector["name"])
    detail = "%d passed, %d failed, %d skipped (other algorithm or settings)" % (passed, failed,
                                                                                 skipped)
    if problems:
        detail += "; failed: " + ", ".join(problems)
    return Check(3, "Vectors over WiFi", failed == 0 and passed > 0, detail)


# --- checks 4, 5, 8 ---------------------------------------------------------------------------

def _simulate(config, requests, link, folder, name):
    out = os.path.join(folder, name + "-output.csv")
    errors = os.path.join(folder, name + "-errors.log")
    try:
        result = Simulation(config, requests, link, out, errors).run()
    finally:
        link.close()
    with open(out, "rb") as f:
        return result, f.read()


def _first_difference(a, b):
    lines_a, lines_b = a.splitlines(), b.splitlines()
    for i in range(max(len(lines_a), len(lines_b))):
        if i >= len(lines_a) or i >= len(lines_b) or lines_a[i] != lines_b[i]:
            return i + 1
    return None


def check_full_run(host, port, config, algo, duration, folder):
    """Checks 4 and 5: the board's run equals the PC run; response times from the board's run."""
    requests = RequestGenerator(config, duration_s=duration).generate()
    write_requests(os.path.join(folder, "requests.csv"), requests)
    _, expected = _simulate(config, requests, InProcessAlgorithmLink(ALGORITHMS[algo]()), folder,
                            "pc")
    link = TcpAlgorithmLink(host, port)
    result, got = _simulate(config, requests, link, folder, "board")
    if got == expected and not result.aborted and not result.failed:
        four = Check(4, "Full run identical to PC", True,
                     "%d requests, output.csv identical" % result.requests)
    else:
        why = []
        if result.aborted:
            why.append("aborted: " + result.aborted)
        if result.failed:
            why.append("%d failed requests" % result.failed)
        line = _first_difference(got, expected)
        if line is not None:
            why.append("output.csv differs from line %d" % line)
        four = Check(4, "Full run identical to PC", False, "; ".join(why))
    times = link.latencies_ms
    if not times:
        five = Check(5, "Response time", False, "no answered request to measure")
    else:
        average, worst = sum(times) / len(times), max(times)
        five = Check(5, "Response time", average < AVERAGE_LIMIT_MS and worst < MAX_LIMIT_MS,
                     "average %.1f ms, maximum %.1f ms (limits %.0f / %.0f)"
                     % (average, worst, AVERAGE_LIMIT_MS, MAX_LIMIT_MS))
    return four, five


def check_long_run(host, port, config, duration, folder):
    requests = RequestGenerator(config, pattern=PATTERNS["up_peak"], duration_s=duration).generate()
    start = time.monotonic()
    result, _ = _simulate(config, requests, TcpAlgorithmLink(host, port), folder, "long")
    detail = "%d requests, %d failed, %.0f s" % (result.requests, result.failed,
                                                 time.monotonic() - start)
    if result.aborted:
        detail += ", aborted: " + result.aborted
    detail += " (read free memory on USB)"
    return Check(8, "Long run", not result.failed and not result.aborted, detail)


# --- report -----------------------------------------------------------------------------------

def _commit():
    try:
        done = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, timeout=5)
        return done.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def write_report(folder, stamp, address, checks):
    by_number = {c.number: c for c in checks}
    five = by_number.get(5)
    timing = five.detail.split(" (")[0] if five and five.passed is not None else ""
    row = "| %s | %s | | | | %s | %s | %s %s | | | %s | automated part |" % (
        time.strftime("%Y-%m-%d"), _commit(), by_number[3].mark, by_number[4].mark,
        five.mark if five else "", timing, by_number[8].mark)
    lines = ["# ESP32 hardware checks, %s" % time.strftime("%Y-%m-%d %H:%M"), "",
             "- Address: %s" % address, "- Firmware commit: %s" % _commit(),
             "- Run files: `%s`" % folder, "", "## Automated checks", ""]
    lines += ["- " + c.line() for c in checks]
    lines += ["", "## Row for the Results Log", "",
              "Copy into `docs/testing/hardware-checklist.md` and fill in the MicroPython version "
              "(the board's first log line), the manual checks (1, 2, 6, 7) and the free memory "
              "of check 8:", "", row, ""]
    path = os.path.join(os.path.dirname(folder), "report-%s.md" % stamp)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


def main(argv=None):
    args = _parser().parse_args(argv)
    address = "%s:%d" % (args.host, args.port)
    try:
        socket.create_connection((args.host, args.port), timeout=5).close()
    except OSError as e:
        print("run_checks: cannot connect to %s (%s)" % (address, e.strerror or e), file=sys.stderr)
        return 1
    config = load_config(args.config)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    folder = os.path.join(args.reports, stamp)
    os.makedirs(folder, exist_ok=True)

    checks = []

    def record(check):
        checks.append(check)
        print(check.line(), flush=True)

    record(check_vectors(args.host, args.port, args.algo))
    for check in check_full_run(args.host, args.port, config, args.algo, args.duration, folder):
        record(check)
    if args.skip_long:
        record(Check(8, "Long run", None, "skipped"))
    else:
        record(check_long_run(args.host, args.port, config, args.long_duration, folder))
    print("report: " + write_report(folder, stamp, address, checks))
    return 0 if all(c.passed is not False for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
