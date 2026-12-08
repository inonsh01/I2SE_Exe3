"""floors_from_contract (FR-004). MicroPython-compatible style."""
from elevator_core.rules import floors_from_contract


def test_range_includes_both_ends_and_basements():
    assert floors_from_contract({"min": -2, "max": 3}) == {-2, -1, 0, 1, 2, 3}


def test_array_keeps_only_listed_floors():
    floors = floors_from_contract([0, 10, 11])
    assert floors == {0, 10, 11}
    assert 5 not in floors


def test_single_floor_range():
    assert floors_from_contract({"min": 4, "max": 4}) == {4}
