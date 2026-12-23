"""DirectionalNearestAllocator baseline (A6). MicroPython-compatible style."""
from alloc_fixtures import config, elevator, request, state
from elevator_core.allocation import ALGORITHMS, DirectionalNearestAllocator
from elevator_core.protocol import AlgorithmSession

TWO = config([elevator("E1", floors={"min": 0, "max": 10}),
              elevator("E2", floors={"min": 0, "max": 10})], floors={"min": 0, "max": 10})


def choose(e1, e2, src, dst):
    session = AlgorithmSession(DirectionalNearestAllocator())
    for msg in (TWO, state("E1", 0, e1[0], e1[1]), state("E2", 0, e2[0], e2[1])):
        session.handle(msg)
    return session.handle(request("R1", 0, src, dst))["elevator_id"]


def test_elevator_on_its_way_beats_a_closer_one_going_away():
    assert choose((6, [0]), (2, [9]), 5, 9) == "E2"


def test_elevator_that_passed_the_floor_is_not_suitable():
    assert choose((6, [9]), (1, [9]), 5, 9) == "E2"


def test_idle_elevator_is_suitable():
    assert choose((6, [0]), (0, []), 5, 9) == "E2"


def test_down_request_takes_the_elevator_going_down():
    assert choose((4, [9]), (9, [0]), 5, 0) == "E2"


def test_nearest_of_all_when_none_is_suitable():
    assert choose((6, [0]), (2, [0]), 5, 9) == "E1"


def test_registered_by_name():
    assert ALGORITHMS["nearest-direction"] is DirectionalNearestAllocator
