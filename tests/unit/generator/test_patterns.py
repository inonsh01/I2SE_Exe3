"""Lobby rule, valid floor pairs (FR-005, FR-009, research R4) and traffic patterns (US2)."""
import pytest

from gen_fixtures import EXAMPLE, config, lift
from generator.patterns import TripTable, lobby_floor

# --- Foundation: lobby rule ---------------------------------------------------------------


def test_lobby_floor_from_metadata_wins():
    cfg = config({"min": 0, "max": 9}, [lift("E1", {"min": 0, "max": 9})], {"lobby_floor": 3})
    assert lobby_floor(cfg) == 3


def test_lobby_is_floor_zero_when_it_exists():
    cfg = config({"min": -2, "max": 9}, [lift("E1", {"min": -2, "max": 9})])
    assert lobby_floor(cfg) == 0


def test_lobby_is_lowest_floor_without_zero():
    cfg = config({"min": 1, "max": 9}, [lift("E1", {"min": 1, "max": 9})])
    assert lobby_floor(cfg) == 1


def test_example_lobby():
    assert lobby_floor(EXAMPLE) == 0


# --- Foundation: valid pairs --------------------------------------------------------------


def served_by_some_elevator(src, dst, cfg):
    from elevator_core.rules import floors_from_contract

    return any(
        src in floors_from_contract(e["floors"]) and dst in floors_from_contract(e["floors"])
        for e in cfg["building"]["elevators"]
    )


def test_every_pair_is_valid():
    table = TripTable(EXAMPLE)
    for src, dst in table.any:
        assert src != dst
        assert served_by_some_elevator(src, dst, EXAMPLE)


def test_basement_pair_served_by_e1_is_present():
    assert (-2, 15) in TripTable(EXAMPLE).any


def test_from_lobby_holds_every_other_floor():
    table = TripTable(EXAMPLE)
    assert table.lobby == 0
    assert sorted(dst for _, dst in table.from_lobby) == [f for f in range(-2, 21) if f != 0]
    assert all(src == 0 for src, _ in table.from_lobby)
    assert all(dst == 0 for _, dst in table.to_lobby) and len(table.to_lobby) == 22


def test_between_never_touches_the_lobby():
    table = TripTable(EXAMPLE)
    assert table.between
    assert all(0 not in pair for pair in table.between)


def test_unserved_pair_is_excluded():
    cfg = config({"min": 0, "max": 6}, [lift("E1", [0, 1]), lift("E2", [5, 6])])
    table = TripTable(cfg)
    assert (1, 5) not in table.any
    assert sorted(table.any) == [(0, 1), (1, 0), (5, 6), (6, 5)]


def test_no_valid_pair_raises():
    cfg = config({"min": 0, "max": 0}, [lift("E1", [0])])
    with pytest.raises(ValueError, match="no valid trip"):
        TripTable(cfg)


def test_lists_are_sorted_and_repeatable():
    a, b = TripTable(EXAMPLE), TripTable(EXAMPLE)
    for name in ("from_lobby", "to_lobby", "between", "any"):
        assert getattr(a, name) == sorted(getattr(a, name))
        assert getattr(a, name) == getattr(b, name)
