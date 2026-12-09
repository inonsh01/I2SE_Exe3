"""Invariant runs (T2, 006 US4): random scenarios simulated and checked from the files alone.

CI runs 24 scenarios; INVARIANT_SCENARIOS=200 pytest tests/invariants runs more locally. Every
fourth scenario is also simulated twice and must be byte-identical (rule 8).
"""
import os

import pytest

from analysis.checker import check_run
from contract_io import check_config, read_requests, write_requests
from elevator_core.allocation import NearestAllocator, SmartAllocator
from generator import PATTERNS, RequestGenerator
from scenarios import scenario
from simulator.links import InProcessAlgorithmLink
from simulator.simulation import Simulation

COUNT = int(os.environ.get("INVARIANT_SCENARIOS", "24"))
ALGORITHMS = {"smart": SmartAllocator, "nearest": NearestAllocator}


def simulate(config, requests, algorithm, out, err):
    link = InProcessAlgorithmLink(ALGORITHMS[algorithm]())
    return Simulation(config, requests, link, out, err).run()


@pytest.mark.parametrize("seed", range(COUNT))
def test_scenario_obeys_every_invariant(tmp_path, seed):
    config, pattern, duration, algorithm = scenario(seed)
    check_config(config)
    requests = RequestGenerator(config, pattern=PATTERNS[pattern], duration_s=duration).generate()
    write_requests(tmp_path / "requests.csv", requests)               # through the files, as T2
    requests = read_requests(tmp_path / "requests.csv", config)
    out, err = tmp_path / "output.csv", tmp_path / "errors.log"
    result = simulate(config, requests, algorithm, out, err)
    assert result.aborted is None and result.failed == 0
    report = check_run(config, requests, out, err)
    assert report.ok, (pattern, algorithm, [(r.number, r.examples) for r in report.results
                                            if r.status == "fail"])
    assert report.warnings == []
    if seed % 4 == 0:
        again = tmp_path / "again.csv"
        simulate(config, requests, algorithm, again, tmp_path / "again.log")
        assert again.read_bytes() == out.read_bytes(), "rule 8: runs differ"
