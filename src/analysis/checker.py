"""Run checker: the nine invariants of T2, checked from the files alone (D21, research R4, R5).

Works for any team's files: it reads only config, requests, output.csv and errors.log.
"""
import collections
import csv
import re
from pathlib import Path

from analysis.run import link, read_errors
from contract_io import EVENTS, OUTPUT_HEADER, ContractError, read_output
from elevator_core.rules import ElevatorSpec, MotionModel

EPS = 0.002  # times have 3 decimals (D18, D21)
EXAMPLES = 5
RULES = {1: "no lost passenger", 2: "time order", 3: "right floors", 4: "same elevator",
         5: "capacity", 6: "no teleporting", 7: "one place at a time", 8: "reproducible",
         9: "format"}
PASS, FAIL, NOT_CHECKED = "pass", "fail", "not checked"
TIME = re.compile(r"^-?\d+\.\d{3}$")
INTEGER = re.compile(r"^-?\d+$")


class RuleResult:
    def __init__(self, number, status, violations=(), note=""):
        self.number = number
        self.name = RULES[number]
        self.status = status
        self.violations = list(violations)
        self.note = note

    @property
    def examples(self):
        return self.violations[:EXAMPLES]


class CheckReport:
    def __init__(self, results, warnings):
        self.results = results
        self.warnings = warnings

    @property
    def ok(self):
        return all(r.status != FAIL for r in self.results)


def _t(x):
    return "%.3f" % x


# --- rule 9: format -----------------------------------------------------------------------

def _format_violations(path):
    """Violations of the exact format (3 decimals, integers, events); the reader checks the rest."""
    violations = []
    with Path(path).open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        next(reader, None)
        for line_number, row in enumerate(reader, start=2):
            if len(row) != len(OUTPUT_HEADER):
                violations.append("line %d: %d fields, expected 7" % (line_number, len(row)))
                continue
            rid, time_s, src, dst, _, event, floor = row
            if not TIME.match(time_s):
                violations.append("line %d (%s): time_s '%s' must have 3 decimals"
                                  % (line_number, rid, time_s))
            for name, value in (("src", src), ("dst", dst), ("floor", floor)):
                if not INTEGER.match(value):
                    violations.append("line %d (%s): %s '%s' is not an integer"
                                      % (line_number, rid, name, value))
            if event not in EVENTS:
                violations.append("line %d (%s): unknown event '%s'" % (line_number, rid, event))
    return violations


# --- rules 1-4: per passenger -------------------------------------------------------------

def _rule_1(journeys, requests):
    violations = []
    for request in requests:
        journey = journeys.get(request["request_id"])
        rid = request["request_id"]
        if journey is None:
            violations.append("%s: no rows and not in errors.log" % rid)
            continue
        for attempt in journey.attempts[:-1]:
            if "PICKUP" in attempt.events:
                violations.append("%s: picked up, then retried" % attempt.request_id)
        last = journey.last
        if "DROPOFF" in last.events or (last.failed and "PICKUP" not in last.events):
            continue
        if "PICKUP" in last.events:
            violations.append("%s: picked up, never dropped off" % last.request_id)
        else:
            violations.append("%s: assigned, never picked up, no retry and not in errors.log"
                              % last.request_id)
    return violations


def _rule_2(rows, journeys, requests):
    violations = []
    seen = collections.Counter((r["request_id"], r["event"]) for r in rows)
    for (rid, event), count in sorted(seen.items()):
        for _ in range(count - 1):
            violations.append("%s: %s appears more than once" % (rid, event))
    request_time = {r["request_id"]: r["time_s"] for r in requests}
    for journey in journeys.values():
        previous = None
        for attempt in journey.attempts:
            times = [(e, attempt.time(e)) for e in EVENTS if e in attempt.events]
            for (e1, t1), (e2, t2) in zip(times, times[1:]):
                if t2 < t1 - EPS:
                    violations.append("%s: %s %s before %s %s"
                                      % (attempt.request_id, e2, _t(t2), e1, _t(t1)))
            assign = attempt.time("ASSIGN")
            if assign is None:
                continue
            if attempt.number == 1 and journey.passenger_id in request_time:
                expected = request_time[journey.passenger_id]
                if abs(assign - expected) > EPS:
                    violations.append("%s: ASSIGN %s, but the request time is %s"
                                      % (attempt.request_id, _t(assign), _t(expected)))
            if previous is not None and assign < previous - EPS:
                violations.append("%s: ASSIGN %s before the previous attempt's ASSIGN %s"
                                  % (attempt.request_id, _t(assign), _t(previous)))
            previous = assign
    return violations


def _rule_3(rows, passenger, requests, specs):
    violations = []
    by_id = {r["request_id"]: r for r in requests}
    for row in rows:
        rid = row["request_id"]
        request = by_id.get(passenger[rid], row)
        if (row["src"], row["dst"]) != (request["src"], request["dst"]):
            violations.append("%s: src/dst %d->%d, but the request is %d->%d"
                              % (rid, row["src"], row["dst"], request["src"], request["dst"]))
        expected = request["dst"] if row["event"] == "DROPOFF" else request["src"]
        if row["floor"] != expected:
            violations.append("%s: %s at floor %d, expected %d"
                              % (rid, row["event"], row["floor"], expected))
        spec = specs.get(row["elevator_id"])
        if spec is None:
            violations.append("%s: unknown elevator %s" % (rid, row["elevator_id"]))
        elif not (spec.serves(request["src"]) and spec.serves(request["dst"])):
            violations.append("%s: %s does not serve both %d and %d"
                              % (rid, row["elevator_id"], request["src"], request["dst"]))
    return violations


def _rule_4(rows):
    elevators = collections.defaultdict(set)
    for row in rows:
        elevators[row["request_id"]].add(row["elevator_id"])
    return ["%s: rows on %s" % (rid, ", ".join(sorted(e))) for rid, e in sorted(elevators.items())
            if len(e) > 1]


# --- rules 5-7: per elevator --------------------------------------------------------------

def _stops(rows):
    """{elevator: [(time, [rows])]} of PICKUP/DROPOFF rows grouped by time, in time order."""
    groups = collections.defaultdict(lambda: collections.defaultdict(list))
    for row in rows:
        if row["event"] != "ASSIGN":
            groups[row["elevator_id"]][round(row["time_s"], 3)].append(row)
    return {e: sorted(g.items()) for e, g in groups.items()}


def _rule_5(stops, specs):
    violations = []
    for elevator, groups in sorted(stops.items()):
        if elevator not in specs:
            continue
        limit, persons = specs[elevator].max_persons, 0
        for time, group in groups:
            persons -= sum(1 for r in group if r["event"] == "DROPOFF")
            if persons < 0:
                violations.append("%s at %s: more drop-offs than passengers" % (elevator, _t(time)))
                persons = 0
            persons += sum(1 for r in group if r["event"] == "PICKUP")
            if persons > limit:
                violations.append("%s at %s: %d on board, max_persons %d"
                                  % (elevator, _t(time), persons, limit))
    return violations


def _rule_6(stops, specs):
    violations = []
    for elevator, groups in sorted(stops.items()):
        spec = specs.get(elevator)
        if spec is None:
            continue
        motion = MotionModel(spec)
        previous = None
        for time, group in groups:
            for floor in sorted({r["floor"] for r in group}):
                if previous and previous[1] != floor:
                    need = (spec.door_close_s + motion.travel_time(floor - previous[1])
                            + spec.door_open_s)
                    if time - previous[0] < need - EPS:
                        violations.append(
                            "%s: floor %d at %s, then floor %d at %s (needs at least %.3f s)"
                            % (elevator, previous[1], _t(previous[0]), floor, _t(time), need))
                previous = (time, floor)
    return violations


def _rule_7(stops):
    violations = []
    for elevator, groups in sorted(stops.items()):
        merged = []  # times within EPS count as one moment
        for time, group in groups:
            if merged and time - merged[-1][0] <= EPS:
                merged[-1][1].extend(group)
            else:
                merged.append((time, list(group)))
        for time, group in merged:
            floors = sorted({r["floor"] for r in group})
            if len(floors) > 1:
                violations.append("%s at %s: on floors %s" % (
                    elevator, _t(time), ", ".join(str(f) for f in floors)))
    return violations


# --- entry point --------------------------------------------------------------------------

def check_run(config, requests, output_path, errors_path=None):
    """Check a run's files. Raises ContractError only for an unreadable errors.log."""
    errors = read_errors(errors_path) if errors_path else []
    try:
        rows = read_output(output_path)
    except (ContractError, OSError) as e:
        results = [RuleResult(n, NOT_CHECKED, note="output.csv unreadable") for n in range(1, 9)]
        results.append(RuleResult(9, FAIL, [str(e)]))
        return CheckReport(results, [])

    request_ids = [r["request_id"] for r in requests]
    journey_list = link(rows, errors, extra_ids=request_ids)
    journeys = {j.passenger_id: j for j in journey_list}
    passenger = {a.request_id: j.passenger_id for j in journey_list for a in j.attempts}
    known = set(request_ids)
    unknown = sorted({passenger[r["request_id"]] for r in rows} - known)
    warnings = []
    if unknown:
        count = sum(1 for r in rows if passenger[r["request_id"]] in unknown)
        warnings.append("%d rows of unknown passengers (%s)" % (count, ", ".join(unknown[:5])))

    specs = {e["id"]: ElevatorSpec.from_dict(e) for e in config["building"]["elevators"]}
    stops = _stops(rows)
    found = {
        1: _rule_1(journeys, requests),
        2: _rule_2(rows, journeys, requests),
        3: _rule_3(rows, passenger, requests, specs),
        4: _rule_4(rows),
        5: _rule_5(stops, specs),
        6: _rule_6(stops, specs),
        7: _rule_7(stops),
        9: _format_violations(output_path),
    }
    results = []
    for number in range(1, 10):
        if number == 8:
            results.append(RuleResult(8, NOT_CHECKED, note="needs two runs"))
        else:
            results.append(RuleResult(number, FAIL if found[number] else PASS, found[number]))
    return CheckReport(results, warnings)
