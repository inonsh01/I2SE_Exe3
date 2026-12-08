"""NearestAllocator baseline (FR-001, FR-002, FR-015, A5). MicroPython-compatible style."""
from alloc_fixtures import EXAMPLE_CONFIG, config, elevator, request, state
from elevator_core.allocation import ALGORITHMS, NearestAllocator
from elevator_core.protocol import AlgorithmSession

TWO = config([elevator("E1", floors={"min": 0, "max": 10}),
              elevator("E2", floors={"min": 0, "max": 10})], floors={"min": 0, "max": 10})


def run(messages, allocator=None):
    errors = []
    session = AlgorithmSession(allocator or NearestAllocator(), on_error=errors.append)
    replies = []
    for msg in messages:
        reply = session.handle(msg)
        if reply is not None:
            replies.append(reply["elevator_id"])
    return replies, errors


def test_closest_elevator_wins():
    replies, _ = run([TWO, state("E1", 0, 2, []), state("E2", 0, 9, []), request("R1", 0, 3, 8)])
    assert replies == ["E1"]  # distance 1 vs 6


def test_equal_distance_goes_to_config_order():
    replies, _ = run([TWO, state("E1", 0, 1, []), state("E2", 0, 5, []), request("R1", 0, 3, 8)])
    assert replies == ["E1"]  # both at distance 2


def test_only_elevators_serving_both_floors():
    msgs = [EXAMPLE_CONFIG, state("E1", 0, 0, []), state("E2", 0, 10, []), request("R1", 0, 3, 12)]
    replies, _ = run(msgs)
    assert replies == ["E1"]  # E2 does not serve floor 3


def test_capacity_is_ignored():
    msgs = [TWO, state("E1", 0, 3, [7], persons=13), state("E2", 0, 9, [], persons=0),
            request("R1", 0, 3, 8)]
    replies, _ = run(msgs)
    assert replies == ["E1"]


def test_initial_floor_used_before_any_state():
    cfg = config([elevator("E1", initial_floor=10), elevator("E2", initial_floor=2)])
    replies, _ = run([cfg, request("R1", 0, 3, 8)])
    assert replies == ["E2"]


def test_unanswerable_request_is_reported():
    # E1 serves 0-2 and E2 serves 0, 8, 9: nobody serves both 1 and 9 (contract §13 rule 6)
    two_gaps = config([elevator("E1", floors=[0, 1, 2]), elevator("E2", floors=[0, 8, 9])])
    replies, errors = run([two_gaps, request("R2", 0, 1, 9)])
    assert replies == [] and len(errors) == 1


def test_request_before_config_is_reported():
    replies, errors = run([request("R1", 0, 3, 8)])
    assert replies == [] and len(errors) == 1


def test_unknown_elevator_state_is_ignored():
    replies, errors = run([TWO, state("E9", 0, 2, []), request("R1", 0, 3, 8)])
    assert replies == ["E1"] and errors == []


def test_registered_by_name():
    assert ALGORITHMS["nearest"] is NearestAllocator
