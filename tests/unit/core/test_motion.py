"""MotionModel (FR-010..FR-012, D8). MicroPython-compatible style.

E1: top speed v = 0.8 floors/s, acceleration a = 0.3 floors/s^2.
"""
from helpers import approx
from elevator_core.rules import ElevatorSpec, MotionModel
from test_spec import E1, E2

M = MotionModel(ElevatorSpec.from_dict(E1))
V = 0.8
A = 0.3


def test_seven_floors_matches_contract_example():
    assert approx(M.travel_time(7), 11.417), M.travel_time(7)


def test_one_floor_never_reaches_top_speed():
    assert approx(M.travel_time(1), 3.651), M.travel_time(1)


def test_zero_distance_takes_no_time():
    assert M.travel_time(0) == 0


def test_formulas_agree_at_the_boundary():
    d = V * V / A
    assert approx(M.travel_time(d), d / V + V / A, 1e-9)
    assert approx(M.travel_time(d), 2 * (d / A) ** 0.5, 1e-9)


def test_other_elevator_uses_its_own_parameters():
    m2 = MotionModel(ElevatorSpec.from_dict(E2))
    assert approx(m2.travel_time(10), 10 / 1.2 + 1.2 / 0.4)


def test_position_at_departure_half_and_arrival():
    t = M.travel_time(7)
    assert approx(M.position_at(0, 7, 0), 0)
    assert approx(M.position_at(0, 7, t / 2), 3.5)
    assert approx(M.position_at(0, 7, t), 7)


def test_position_is_clamped_outside_the_trip():
    assert M.position_at(0, 7, -1) == 0
    assert M.position_at(0, 7, 100) == 7


def test_position_going_down_mirrors_going_up():
    t = M.travel_time(7)
    for e in (0.5, 2.0, 5.0, 9.0):
        assert approx(M.position_at(7, 0, e), 7 - M.position_at(0, 7, e))
    assert approx(M.position_at(3, -2, t * 2), -2)


def test_position_short_trip_triangle():
    t = M.travel_time(1)
    assert approx(M.position_at(4, 5, t / 2), 4.5)


def test_speed_profile():
    t = M.travel_time(7)
    assert M.speed_at(0, 7, 0) == 0
    assert approx(M.speed_at(0, 7, t / 2), V)
    assert approx(M.speed_at(0, 7, t), 0)
    assert approx(M.speed_at(0, 7, 1.0), A * 1.0)


def test_braking_distance_at_top_speed():
    assert approx(M.braking_distance(V), 1.067)


def _time_passing_four_at_top_speed():
    # accelerate for v/a (covering v^2/2a floors), then cruise up to floor 4.0
    return V / A + (4.0 - V * V / (2 * A)) / V


def test_cannot_stop_one_floor_ahead_at_top_speed():
    e = _time_passing_four_at_top_speed()
    assert approx(M.position_at(0, 10, e), 4.0)
    assert not M.can_stop_at(0, 10, e, 5)


def test_can_stop_two_floors_ahead_at_top_speed():
    assert M.can_stop_at(0, 10, _time_passing_four_at_top_speed(), 6)


def test_cannot_stop_at_a_floor_behind():
    assert not M.can_stop_at(0, 10, _time_passing_four_at_top_speed(), 3)


def test_can_stop_when_going_down():
    e = _time_passing_four_at_top_speed()  # passing 6.0 on 10 -> 0
    assert approx(M.position_at(10, 0, e), 6.0)
    assert not M.can_stop_at(10, 0, e, 5)
    assert M.can_stop_at(10, 0, e, 4)
