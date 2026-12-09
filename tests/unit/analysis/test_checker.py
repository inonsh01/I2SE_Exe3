"""The run checker: nine invariants from the files alone (006 US3, T2, D21, research R5).

BASE is a small valid run on the contract example: R1 is the contract's golden passenger, R4
boards at R1's dropoff stop, R5 retries as R5-2, and R6 failed (errors.log). Each broken copy
breaks one rule.
"""
import copy

import pytest

from analysis.checker import check_run
from analysis_fixtures import example, trip, write_errors, write_output

REQUESTS = [{"request_id": "R1", "time_s": 3.1, "src": 0, "dst": 7},
            {"request_id": "R2", "time_s": 4.0, "src": 0, "dst": 12},
            {"request_id": "R5", "time_s": 5.0, "src": 0, "dst": 15},
            {"request_id": "R6", "time_s": 6.0, "src": 0, "dst": 5},
            {"request_id": "R4", "time_s": 20.0, "src": 7, "dst": 3}]
BASE = (trip("R1", 0, 7, 3.1, 5.1, 22.217)
        + trip("R2", 0, 12, 4.0, 17.133, 35.133, elevator="E2")
        + trip("R5", 0, 15, 5.0, elevator="E2")
        + trip("R5-2", 0, 15, 18.2, 53.133, 73.633, elevator="E2")
        + trip("R4", 7, 3, 20.0, 22.217, 35.584))
ERRORS = [("R6", 6.0, "timeout: no response within 5 s")]


def check(tmp_path, rows, config=None, errors=ERRORS, requests=REQUESTS, sort=True):
    rows = sorted(rows, key=lambda r: float(r[1])) if sort else rows
    out = write_output(tmp_path / "o.csv", rows)
    log = write_errors(tmp_path / "e.log", errors) if errors is not None else None
    return check_run(config or example(), requests, out, log)


def failed(report):
    return {r.number for r in report.results if r.status == "fail"}


def replace(rows, request_id, event, **changes):
    """A copy of rows with one row's fields changed (time_s, elevator_id, floor)."""
    index = {"time_s": 1, "elevator_id": 4, "floor": 6}
    out = []
    for row in rows:
        if row[0] == request_id and row[5] == event:
            row = list(row)
            for key, value in changes.items():
                row[index[key]] = value
            row = tuple(row)
        out.append(row)
    return out


def test_valid_run_passes(tmp_path):
    report = check(tmp_path, BASE)
    assert report.ok and failed(report) == set() and report.warnings == []
    statuses = {r.number: r.status for r in report.results}
    assert statuses == {1: "pass", 2: "pass", 3: "pass", 4: "pass", 5: "pass", 6: "pass",
                        7: "pass", 8: "not checked", 9: "pass"}
    assert [r.name for r in report.results][:2] == ["no lost passenger", "time order"]


def test_rule_1_lost_passenger(tmp_path):
    rows = [r for r in BASE if not (r[0] == "R2" and r[5] == "DROPOFF")]
    report = check(tmp_path, rows)
    assert failed(report) == {1} and not report.ok
    assert any("R2" in v for v in report.results[0].violations)


def test_rule_1_assigned_never_picked_up_and_missing_failure(tmp_path):
    rows = [r for r in BASE if r[0] != "R5-2"]
    report = check(tmp_path, rows, errors=[])
    assert failed(report) == {1}
    assert len(report.results[0].violations) == 2      # R5 stranded, R6 has no rows and no error


def test_rule_2_time_order(tmp_path):
    report = check(tmp_path, replace(BASE, "R4", "ASSIGN", time_s=23.0))
    assert failed(report) == {2}


def test_rule_3_right_floors(tmp_path):
    report = check(tmp_path, replace(BASE, "R4", "DROPOFF", floor=4))
    assert failed(report) == {3}


def test_rule_3_elevator_must_serve_the_floors(tmp_path):
    rows = [r if r[0] != "R1" else r[:4] + ("E2",) + r[5:] for r in BASE]   # E2 misses 7
    assert 3 in failed(check(tmp_path, rows))


def test_rule_4_same_elevator(tmp_path):
    report = check(tmp_path, replace(BASE, "R2", "ASSIGN", elevator_id="E1"))
    assert failed(report) == {4}


def test_rule_5_capacity(tmp_path):
    config = example()
    config["building"]["elevators"][0]["max_persons"] = 1
    assert check(tmp_path, BASE, config).ok          # R1 leaves as R4 enters: still 1
    report = check(tmp_path, BASE + trip("R7", 0, 7, 3.1, 5.1, 22.217), config,
                   requests=REQUESTS + [{"request_id": "R7", "time_s": 3.1, "src": 0, "dst": 7}])
    assert failed(report) == {5}


def test_rule_5_drop_offs_count_first_whatever_the_row_order(tmp_path):
    config = example()
    config["building"]["elevators"][0]["max_persons"] = 1
    rows = sorted(BASE, key=lambda r: (r[1], r[5] != "PICKUP"))   # PICKUP rows first at a time
    assert check(tmp_path, rows, config, sort=False).ok


def test_rule_6_no_teleporting(tmp_path):
    report = check(tmp_path, replace(BASE, "R4", "DROPOFF", time_s=30.0))
    assert failed(report) == {6}


def test_rule_7_one_place_at_a_time(tmp_path):
    report = check(tmp_path, replace(BASE, "R5-2", "PICKUP", time_s=35.133))  # E2 is at 12
    assert failed(report) == {6, 7}      # being in two places is also arriving too fast


def test_rule_9_format(tmp_path):
    report = check(tmp_path, replace(BASE, "R1", "PICKUP", time_s="5.1"))
    assert failed(report) == {9}


def test_unreadable_output_skips_other_rules(tmp_path):
    out = tmp_path / "o.csv"
    out.write_text("request_id,time,src,dst,elevator_id,event,floor\n")
    report = check_run(example(), REQUESTS, out)
    assert failed(report) == {9}
    assert {r.status for r in report.results if r.number != 9} == {"not checked"}


def test_unknown_ids_are_warnings(tmp_path):
    report = check(tmp_path, BASE + [("X1", 1.0, 0, 5, "E1", "ASSIGN", 0)])
    assert report.ok and report.warnings == ["1 rows of unknown passengers (X1)"]


def test_examples_are_capped_at_five(tmp_path):
    rows = BASE + [("R1", 3.1 + i, 0, 7, "E1", "ASSIGN", 0) for i in range(1, 9)]
    report = check(tmp_path, rows)
    rule2 = report.results[1]
    assert len(rule2.violations) == 8 and len(rule2.examples) == 5


@pytest.mark.parametrize("allocator", ["smart", "nearest"])
def test_real_simulator_run_passes(tmp_path, allocator):
    from elevator_core.allocation import NearestAllocator, SmartAllocator
    from generator import PATTERNS, RequestGenerator
    from simulator.links import InProcessAlgorithmLink
    from simulator.simulation import Simulation

    config = example()
    requests = RequestGenerator(config, pattern=PATTERNS["lunch"], duration_s=600).generate()
    algorithm = SmartAllocator() if allocator == "smart" else NearestAllocator()
    out, log = tmp_path / "o.csv", tmp_path / "e.log"
    Simulation(config, requests, InProcessAlgorithmLink(algorithm), out, log).run()
    report = check_run(config, requests, out, log)
    assert report.ok, [r.examples for r in report.results if r.status == "fail"]


def test_one_hour_is_analyzed_and_checked_quickly(tmp_path):
    import time

    from analysis.metrics import Metrics
    from analysis.run import RunData
    from analysis_fixtures import CONFIG_PATH
    from elevator_core.allocation import SmartAllocator
    from generator import PATTERNS, RequestGenerator
    from simulator.links import InProcessAlgorithmLink
    from simulator.simulation import Simulation

    config = example()
    requests = RequestGenerator(config, pattern=PATTERNS["up_peak"], duration_s=3600).generate()
    out, log = tmp_path / "o.csv", tmp_path / "e.log"
    Simulation(config, requests, InProcessAlgorithmLink(SmartAllocator()), out, log).run()
    start = time.perf_counter()
    metrics = Metrics.compute(RunData.load(CONFIG_PATH, out, log))
    analyzed = time.perf_counter() - start
    start = time.perf_counter()
    report = check_run(config, requests, out, log)
    checked = time.perf_counter() - start
    assert metrics.delivered == len(requests) and report.ok
    print("one hour: analyze %.2f s, check %.2f s" % (analyzed, checked))
    assert analyzed < 5.0 and checked < 5.0  # SC-004
