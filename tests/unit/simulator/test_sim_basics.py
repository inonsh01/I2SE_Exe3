"""EventQueue, Trip, kinematics, and the no-allocation-import rule (005 foundation)."""
import ast

import pytest

from elevator_core.rules import ElevatorSpec, MotionModel
from sim_fixtures import REPO, lift
from simulator.events import DoorsOpen, EventQueue
from simulator.kinematics import first_stoppable_floor, time_to_cover
from simulator.trip import Trip

MOTION = MotionModel(ElevatorSpec.from_dict(lift()))


# --- EventQueue ---------------------------------------------------------------------------


def test_queue_pops_by_time_then_scheduling_order():
    q = EventQueue()
    a, b, c = DoorsOpen(5.0, "E1"), DoorsOpen(1.0, "E1"), DoorsOpen(5.0, "E2")
    for e in (a, b, c):
        q.schedule(e)
    assert [q.pop(), q.pop(), q.pop()] == [b, a, c]
    assert q.is_empty()


# --- Trip ---------------------------------------------------------------------------------


def test_trip_from_request_and_back():
    trip = Trip.from_request({"request_id": "R5", "time_s": 3.1, "src": 0, "dst": 7})
    assert (trip.request_id, trip.original_id, trip.attempt) == ("R5", "R5", 1)
    assert trip.direction == "up" and trip.status == "waiting"
    assert trip.as_request() == {"request_id": "R5", "time_s": 3.1, "src": 0, "dst": 7}


def test_retry_ids():
    trip = Trip.from_request({"request_id": "R5", "time_s": 3.1, "src": 9, "dst": 2})
    second = trip.make_retry(10.0)
    assert (second.request_id, second.original_id, second.attempt) == ("R5-2", "R5", 2)
    assert second.request_time == 10.0 and second.direction == "down"
    assert second.make_retry(20.0).request_id == "R5-3"


# --- Kinematics ---------------------------------------------------------------------------


def test_time_to_cover_full_trip():
    assert abs(time_to_cover(MOTION, 7, 7) - 11.417) < 0.001
    assert time_to_cover(MOTION, 7, 0) == 0.0


@pytest.mark.parametrize("distance", [1, 2, 7, 20])
def test_time_to_cover_inverts_position(distance):
    total = MOTION.travel_time(distance)
    for k in range(1, 10):
        t = total * k / 10
        x = MOTION.position_at(0, distance, t)
        assert abs(time_to_cover(MOTION, distance, x) - t) < 1e-9


def test_first_stoppable_floor_at_rest_and_moving():
    # just departed: it can stop at the next floor
    assert first_stoppable_floor(MOTION, 0, 10, 0.0) == 1
    # at full speed, the stop point is position + 0.8^2 / (2 * 0.3) = +1.067 floors
    elapsed = 4.5  # cruising: position 2.533, stop point 3.6
    assert first_stoppable_floor(MOTION, 0, 10, elapsed) == 4
    # at t = 5 the stop point is exactly 4.000, and stopping there is still allowed (can_stop_at)
    assert first_stoppable_floor(MOTION, 0, 10, 5.0) == 4
    assert MOTION.can_stop_at(0, 10, 5.0, 4)
    # going down
    assert first_stoppable_floor(MOTION, 10, 0, 0.0) == 9
    # never beyond the target
    assert first_stoppable_floor(MOTION, 0, 2, MOTION.travel_time(2) - 0.01) == 2


# --- D14: the simulator never imports the allocation module --------------------------------


def test_simulator_does_not_import_allocation():
    for path in (REPO / "src" / "simulator").glob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert node.module != "elevator_core.allocation", path.name
            elif isinstance(node, ast.Import):
                assert all(a.name != "elevator_core.allocation" for a in node.names), path.name
