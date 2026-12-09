"""Helpers for the what-if tests: small buildings and a run that returns rows and the result."""
import json

from analysis.checker import check_run
from contract_io import read_output
from elevator_core.allocation import SmartAllocator
from whatif.simulation import WhatIfSimulation


def lift(id, floors=None, initial_floor=0, max_persons=13):
    return {"id": id, "floors": floors or {"min": 0, "max": 20}, "initial_floor": initial_floor,
            "max_weight_kg": 75.0 * max_persons, "max_persons": max_persons, "door_open_s": 2.0,
            "door_close_s": 2.5, "max_speed_floors_per_s": 0.8, "acceleration_floors_per_s2": 0.3,
            "boarding_time_s": {"mean": 1.2, "std": 0.0, "min": 0.3}}


def building(*elevators, seed=7):
    return {"seed": seed, "building": {"name": "T", "floors": {"min": 0, "max": 20},
                                       "metadata": {"lobby_floor": 0},
                                       "elevators": list(elevators)}}


def req(rid, t, src, dst):
    return {"request_id": rid, "time_s": t, "src": src, "dst": dst}


def run(tmp_path, config, requests, allocator=None, check=True, **options):
    out, errors = tmp_path / "out.csv", tmp_path / "errors.log"
    sim = WhatIfSimulation(config, requests, allocator or SmartAllocator(), out, errors, **options)
    result = sim.run()
    if check:
        config_path = tmp_path / "config.json"
        config_path.write_text(json.dumps(config))
        report = check_run(config, requests, out, errors)
        assert report.ok, [(r.number, r.examples) for r in report.results if r.status == "fail"]
    return sim, result, read_output(out)


def times(rows, event, rid):
    return [r["time_s"] for r in rows if r["event"] == event and r["request_id"] == rid]
