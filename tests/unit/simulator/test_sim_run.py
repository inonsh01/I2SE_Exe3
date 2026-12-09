"""Simulation with the in-process link: golden run, determinism, completeness (005 US1)."""
import collections

import pytest

from contract_io import read_output
from elevator_core.allocation import NearestAllocator, SmartAllocator
from generator import PATTERNS, RequestGenerator
from sim_fixtures import example
from simulator.links import InProcessAlgorithmLink
from simulator.simulation import Simulation

R1 = {"request_id": "R1", "time_s": 3.1, "src": 0, "dst": 7}


def simulate(tmp_path, config, requests, allocator=None, name="run"):
    out, err = tmp_path / (name + ".csv"), tmp_path / (name + ".log")
    link = InProcessAlgorithmLink(allocator or SmartAllocator())
    result = Simulation(config, requests, link, out, err).run()
    return result, out, err


def generated(pattern, duration, config=None):
    config = config or example()
    return RequestGenerator(config, pattern=PATTERNS[pattern], duration_s=duration).generate()


def test_golden_run(tmp_path):
    result, out, err = simulate(tmp_path, example(std=0.0), [R1])
    assert out.read_text().splitlines() == [
        "request_id,time_s,src,dst,elevator_id,event,floor",
        "R1,3.100,0,7,E1,ASSIGN,0",
        "R1,5.100,0,7,E1,PICKUP,0",
        "R1,22.217,0,7,E1,DROPOFF,7",
    ]
    assert err.read_text().splitlines() == ["request_id,time_s,reason"]
    assert (result.requests, result.retries, result.failed, result.aborted) == (1, 0, 0, None)


def test_two_runs_are_byte_identical(tmp_path):
    requests = generated("up_peak", 600)
    _, a, _ = simulate(tmp_path, example(), requests, name="a")
    _, b, _ = simulate(tmp_path, example(), requests, name="b")
    assert a.read_bytes() == b.read_bytes()


def check_run(out, requests, config):
    rows = read_output(out)
    times = [r["time_s"] for r in rows]
    assert times == sorted(times), "rows are not in time order"

    by_id = collections.defaultdict(dict)
    for r in rows:
        assert r["event"] not in by_id[r["request_id"]], (r, "duplicate event")
        by_id[r["request_id"]][r["event"]] = r
    for request in requests:
        rid = request["request_id"]
        attempt, chain = 1, [rid]
        while True:
            events = by_id[chain[-1]]
            assert "ASSIGN" in events, chain
            if "PICKUP" in events:
                break
            attempt += 1
            chain.append("%s-%d" % (rid, attempt))
        final = by_id[chain[-1]]
        assert "DROPOFF" in final, chain
        assert final["ASSIGN"]["time_s"] <= final["PICKUP"]["time_s"] <= final["DROPOFF"]["time_s"]
        assert final["PICKUP"]["floor"] == request["src"]
        assert final["DROPOFF"]["floor"] == request["dst"]
        assert len({e["elevator_id"] for e in final.values()}) == 1

    capacity = {e["id"]: e["max_persons"] for e in config["building"]["elevators"]}
    load = collections.Counter()
    for r in rows:
        if r["event"] == "PICKUP":
            load[r["elevator_id"]] += 1
            assert load[r["elevator_id"]] <= capacity[r["elevator_id"]], r
        elif r["event"] == "DROPOFF":
            load[r["elevator_id"]] -= 1
    assert all(v == 0 for v in load.values())


@pytest.mark.parametrize("pattern", sorted(PATTERNS))
@pytest.mark.parametrize("algorithm", [SmartAllocator, NearestAllocator])
def test_every_passenger_is_delivered(tmp_path, pattern, algorithm):
    config = example()
    requests = generated(pattern, 300, config)
    result, out, err = simulate(tmp_path, config, requests, algorithm())
    assert result.failed == 0 and result.aborted is None
    check_run(out, requests, config)


def test_header_only(tmp_path):
    result, out, err = simulate(tmp_path, example(), [])
    assert out.read_text().splitlines() == ["request_id,time_s,src,dst,elevator_id,event,floor"]
    assert result.requests == 0


def test_summary_lines(tmp_path):
    result, _, _ = simulate(tmp_path, example(std=0.0), [R1])
    lines = result.summary_lines()
    assert lines[0].startswith("simulated 1 requests (0 retries), 0 failed, in ")
    assert lines[1].startswith("algorithm response time: min ")
