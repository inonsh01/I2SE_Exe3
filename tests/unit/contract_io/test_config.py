"""load_config / check_config: schema + contract §13 rules 1-5, 7 (FR-001..FR-004, SC-001)."""
import copy
import json
from pathlib import Path

import pytest

from contract_io import ContractError, check_config, load_config

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "contracts" / "example.config.json"
CONFIGS = REPO / "tests" / "fixtures" / "configs"


def test_example_config_is_accepted():
    config = load_config(EXAMPLE)
    elevators = config["building"]["elevators"]
    assert [e["id"] for e in elevators] == ["E1", "E2"]
    assert elevators[1]["floors"][:2] == [0, 10]


def test_config_is_returned_unchanged():
    assert load_config(EXAMPLE) == json.loads(EXAMPLE.read_text())


@pytest.mark.parametrize(
    "fixture, expected_parts",
    [
        ("unknown_key.json", ["building.elevators[0]", "speed"]),
        ("missing_key.json", ["building.elevators[1]", "max_persons"]),
        ("duplicate_id.json", ["E1", "rule 1"]),
        ("elevator_floor_outside.json", ["E2", "25", "rule 2"]),
        ("initial_floor_not_served.json", ["E2", "initial_floor", "5", "rule 3"]),
        ("range_max_lt_min.json", ["building.floors", "-3", "2", "rule 4"]),
        ("boarding_min_gt_mean.json", ["E1", "boarding_time_s", "rule 5"]),
        ("lobby_outside.json", ["lobby_floor", "30", "rule 7"]),
    ],
)
def test_broken_config_is_rejected_with_a_named_problem(fixture, expected_parts):
    with pytest.raises(ContractError) as info:
        load_config(CONFIGS / fixture)
    message = str(info.value)
    for part in expected_parts:
        assert part in message, f"{part!r} not in {message!r}"


def test_elevator_range_with_max_below_min_is_rejected():
    config = json.loads(EXAMPLE.read_text())
    config["building"]["elevators"][0]["floors"] = {"min": 5, "max": 1}
    with pytest.raises(ContractError, match=r"E1.*rule 4"):
        check_config(config)


def test_check_config_works_on_an_in_memory_dict():
    config = json.loads(EXAMPLE.read_text())
    check_config(copy.deepcopy(config))
    config["building"]["elevators"][1]["initial_floor"] = 5
    with pytest.raises(ContractError, match="E2"):
        check_config(config)


def test_malformed_json_is_a_contract_error(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{ not json")
    with pytest.raises(ContractError, match="bad.json"):
        load_config(path)
