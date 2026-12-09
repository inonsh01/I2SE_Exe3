"""Arrival rate: default rate and Poisson behaviour (US3, FR-011..FR-013)."""
import copy

from gen_fixtures import EXAMPLE
from generator import PATTERNS, RequestGenerator, default_rate


def gaps(requests):
    times = [0.0] + [r["time_s"] for r in requests]
    return [b - a for a, b in zip(times, times[1:])]


def test_default_rate_from_occupants():
    assert abs(default_rate(PATTERNS["up_peak"], 900) - 21.6) < 1e-9
    assert abs(default_rate(PATTERNS["down_peak"], 900) - 21.6) < 1e-9
    assert abs(default_rate(PATTERNS["lunch"], 900) - 10.8) < 1e-9
    assert abs(default_rate(PATTERNS["interfloor"], 900) - 5.4) < 1e-9


def test_default_rate_without_occupants():
    assert default_rate(PATTERNS["up_peak"], None) == 10.0
    assert default_rate(PATTERNS["interfloor"], 0) == 10.0  # a rate of 0 would mean no requests


def test_explicit_rate_gives_expected_count():
    requests = RequestGenerator(EXAMPLE, duration_s=3600, rate_per_min=10).generate()
    assert 540 <= len(requests) <= 660


def test_gaps_look_like_independent_arrivals():
    g = gaps(RequestGenerator(EXAMPLE, duration_s=3600, rate_per_min=10).generate())
    mean = sum(g) / len(g)
    assert abs(mean - 6.0) <= 0.6
    assert any(x < 1.0 for x in g)
    assert any(x > 15.0 for x in g)


def test_default_rate_used_and_not_capped_by_occupants():
    gen = RequestGenerator(EXAMPLE)
    assert abs(gen.rate_per_min - 21.6) < 1e-9
    requests = gen.generate()
    assert 1166 <= len(requests) <= 1426
    assert len(requests) > 900


def test_default_rate_without_metadata_is_10():
    cfg = copy.deepcopy(EXAMPLE)
    del cfg["building"]["metadata"]
    assert RequestGenerator(cfg).rate_per_min == 10.0


def test_rate_is_constant_over_time():
    requests = RequestGenerator(EXAMPLE, duration_s=3600, rate_per_min=100).generate()
    first = sum(1 for r in requests if r["time_s"] <= 1800)
    second = len(requests) - first
    assert abs(first - second) <= 0.15 * max(first, second)


def test_one_hour_of_peak_traffic_is_fast(tmp_path):
    import time

    from contract_io import write_requests

    start = time.perf_counter()
    requests = RequestGenerator(EXAMPLE, pattern=PATTERNS["up_peak"]).generate()
    write_requests(tmp_path / "r.csv", requests)
    assert time.perf_counter() - start < 2.0  # SC-005
