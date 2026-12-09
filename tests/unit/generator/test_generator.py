"""RequestGenerator: contract-valid, reproducible request lists (US1, FR-001..FR-006)."""
import copy
import random

from contract_io import read_requests, write_requests
from gen_fixtures import EXAMPLE
from generator import RequestGenerator
from generator.patterns import PATTERNS

INTERFLOOR = PATTERNS["interfloor"]


def make(config=EXAMPLE, duration_s=3600, rate_per_min=10, pattern=INTERFLOOR):
    return RequestGenerator(config, pattern=pattern, duration_s=duration_s,
                            rate_per_min=rate_per_min).generate()


def test_written_file_passes_the_contract_reader(tmp_path):
    requests = make()
    path = tmp_path / "requests.csv"
    write_requests(path, requests)
    assert read_requests(path, EXAMPLE) == requests


def test_same_inputs_give_same_list_and_same_bytes(tmp_path):
    a, b = make(), make()
    assert a == b
    write_requests(tmp_path / "a.csv", a)
    write_requests(tmp_path / "b.csv", b)
    assert (tmp_path / "a.csv").read_bytes() == (tmp_path / "b.csv").read_bytes()


def test_different_seed_gives_different_list():
    other = copy.deepcopy(EXAMPLE)
    other["seed"] = EXAMPLE["seed"] + 1
    assert make(other) != make()


def test_times_stay_within_duration():
    requests = make(duration_s=600)
    assert requests
    assert all(0 <= r["time_s"] <= 600 for r in requests)


def test_ids_in_order_and_times_strictly_increasing_with_3_decimals():
    requests = make()
    assert [r["request_id"] for r in requests] == [f"R{i}" for i in range(1, len(requests) + 1)]
    times = [r["time_s"] for r in requests]
    assert all(a < b for a, b in zip(times, times[1:]))
    assert all(round(t, 3) == t for t in times)


def test_zero_duration_gives_empty_list():
    assert make(duration_s=0) == []


def test_very_high_rate_still_valid(tmp_path):
    requests = make(duration_s=600, rate_per_min=1000)
    times = [r["time_s"] for r in requests]
    assert all(a < b for a, b in zip(times, times[1:]))
    path = tmp_path / "busy.csv"
    write_requests(path, requests)
    assert len(read_requests(path, EXAMPLE)) == len(requests)


def test_global_random_state_does_not_matter():
    random.seed(1)
    a = make()
    random.seed(999)
    random.random()
    assert make() == a


def test_default_pattern_follows_building_type():
    assert RequestGenerator(EXAMPLE).pattern.name == "up_peak"  # office
