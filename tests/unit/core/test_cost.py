"""CostFunction (FR-009, A2). MicroPython-compatible style."""
from alloc_fixtures import elevator, request
from helpers import approx
from elevator_core.allocation import CostFunction, ElevatorModel
from elevator_core.rules import ElevatorSpec


def test_cost_with_priority():
    # contract example: total 22.217 - 3.1 = 19.117, wait 2.0 -> 4 / 1200
    assert approx(CostFunction().passenger_cost(3.1, 5.1, 22.217), 19.117 + 4 / 1200, 1e-9)


def test_cost_without_priority():
    assert approx(CostFunction(use_priority=False).passenger_cost(3.1, 5.1, 22.217), 19.117, 1e-9)


def test_wait_scale_changes_only_the_waiting_term():
    assert approx(CostFunction(wait_scale=60).passenger_cost(0.0, 30.0, 50.0), 50 + 900 / 60, 1e-9)


def test_total_sums_every_passenger():
    m = ElevatorModel(ElevatorSpec.from_dict(elevator("E1")))
    m.commit(request("R1", 3.1, 0, 7))
    m.commit(request("R2", 3.1, 0, 7))
    tl = m.timeline(3.1)
    f = CostFunction()
    expected = sum(f.passenger_cost(3.1, tl.pickup_time(i), tl.dropoff_time(i)) for i in ("R1", "R2"))
    assert approx(f.total(tl, m.passengers), expected, 1e-9)
