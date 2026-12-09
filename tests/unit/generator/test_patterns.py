"""Lobby rule, valid floor pairs (FR-005, FR-009, research R4) and traffic patterns (US2)."""
import pytest

from gen_fixtures import EXAMPLE, config, count_kinds, lift
from generator import RequestGenerator
from generator.patterns import PATTERNS, TripTable, lobby_floor, pattern_for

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


# --- Patterns (US2) -----------------------------------------------------------------------

def big(pattern_name, cfg=EXAMPLE):
    return RequestGenerator(cfg, pattern=PATTERNS[pattern_name], duration_s=3600,
                            rate_per_min=100).generate()


def assert_mix(requests, lobby, expected):
    assert len(requests) >= 2000
    for got, want in zip(count_kinds(requests, lobby), expected):
        assert abs(got - want) <= 0.03, (count_kinds(requests, lobby), expected)


def test_up_peak_mix():
    assert_mix(big("up_peak"), 0, (0.85, 0.10, 0.05))


def test_down_peak_mix():
    assert_mix(big("down_peak"), 0, (0.05, 0.10, 0.85))


def test_lunch_mix():
    assert_mix(big("lunch"), 0, (0.40, 0.20, 0.40))


def test_interfloor_has_no_lobby_preference():
    table = TripTable(EXAMPLE)
    uniform = len(table.from_lobby) / len(table.any)
    requests = big("interfloor")
    from_lobby, _, _ = count_kinds(requests, 0)
    assert abs(from_lobby - uniform) <= 0.03
    assert {r["src"] for r in requests} == set(range(-2, 21))


def test_default_pattern_by_building_type():
    assert pattern_for("office") is PATTERNS["up_peak"]
    assert pattern_for("residential") is PATTERNS["down_peak"]
    assert pattern_for("hotel") is PATTERNS["interfloor"]
    assert pattern_for(None) is PATTERNS["interfloor"]


def test_up_peak_starts_at_custom_lobby():
    cfg = config({"min": 0, "max": 12}, [lift("E1", {"min": 0, "max": 12})], {"lobby_floor": 3})
    requests = big("up_peak", cfg)
    assert count_kinds(requests, 3)[0] > 0.8


def test_missing_trip_kind_is_renormalized():
    # The lobby (0) is served by E1 alone, so no trip can start or end there.
    cfg = config({"min": 0, "max": 5}, [lift("E1", [0]), lift("E2", {"min": 1, "max": 5})])
    requests = big("up_peak", cfg)
    assert requests
    assert all(0 not in (r["src"], r["dst"]) for r in requests)


def test_pick_trip_walks_cumulative_shares():
    table = TripTable(EXAMPLE)
    up = PATTERNS["up_peak"]
    assert up.pick_trip(0.0, 0.0, table) == table.from_lobby[0]
    assert up.pick_trip(0.9, 0.0, table) == table.between[0]
    assert up.pick_trip(0.97, 0.999, table) == table.to_lobby[-1]
