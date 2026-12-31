"""Timeline predictions (FR-006..FR-008, research R4). MicroPython-compatible style.

E1 numbers (v 0.8, a 0.3, doors 2.0 / 2.5, mean boarding 1.2), travel_time:
1 floor 3.6515, 2 floors 5.1640 (triangle), 3 floors 6.4167, 4 floors 7.6667,
5 floors 8.9167, 6 floors 10.1667, 7 floors 11.4167.
"""
from alloc_fixtures import elevator, request, state
from helpers import approx
from elevator_core.allocation import ElevatorModel
from elevator_core.rules import ElevatorSpec


def model(**kw):
    return ElevatorModel(ElevatorSpec.from_dict(elevator("E1", **kw)))


def test_contract_example_timeline():
    # idle at 0: doors open at 3.10 + 2.0 = 5.100; then 1.2 + 2.5 + 11.4167 + 2.0 -> 22.217
    m = model()
    m.commit(request("R1", 3.1, 0, 7))
    tl = m.timeline(3.1)
    assert approx(tl.pickup_time("R1"), 5.100), tl.pickup_time("R1")
    assert approx(tl.dropoff_time("R1"), 22.217), tl.dropoff_time("R1")
    assert not tl.is_full_at_pickup("R1")


def test_starts_at_state_time_when_later_than_now():
    m = model()
    m.sync(state("E1", 10.0, 0, []))
    m.commit(request("R1", 4.0, 0, 3))
    assert approx(m.timeline(4.0).pickup_time("R1"), 12.0)


def test_idle_at_pickup_floor_opens_immediately():
    m = model()
    m.commit(request("R1", 5.0, 0, 3))
    assert approx(m.timeline(5.0).pickup_time("R1"), 7.0)


def test_exits_before_boarding_at_the_same_stop():
    # A (0->5) boards at t=1. B (5->8) is committed. Walk from floor 0 at t=1:
    # stop 5: 1 + 8.9167 + 2 = 11.917 (doors open: A's dropoff = B's pickup)
    #         + 1.2 (A exits) + 1.2 (B boards) + 2.5 = 16.817
    # stop 8: + 6.4167 + 2 = 25.233 (B's dropoff)
    m = model()
    m.commit(request("A", 0.0, 0, 5))
    m.sync(state("E1", 1.0, 0, [5]))
    m.commit(request("B", 1.0, 5, 8))
    tl = m.timeline(1.0)
    assert approx(tl.dropoff_time("A"), 11.917)
    assert approx(tl.pickup_time("B"), 11.917)
    assert approx(tl.dropoff_time("B"), 25.233)


def test_left_behind_passenger_waits_for_the_return_trip():
    # capacity 2: P1 and P2 (0->6) on board at t=1; C (4->9) committed -> queue [4, 6, 9]
    # stop 4: 1 + 7.6667 + 2 = 10.667 (C left behind, no boarding) + 2.5 = 13.167
    # stop 6: + 5.1640 + 2 = 20.331 (P1, P2 drop) + 2.4 + 2.5 = 25.231
    # stop 9: + 6.4167 + 2 = 33.647 (nobody leaves) + 2.5 = 36.147, the end of the queue
    # back to 4: + 8.9167 + 2 = 47.064 (C's pickup) + 1.2 + 2.5 + 8.9167 + 2 = 61.681 (dropoff)
    m = model(max_persons=2)
    m.commit(request("P1", 0.0, 0, 6))
    m.commit(request("P2", 0.0, 0, 6))
    m.sync(state("E1", 1.0, 0, [6]))
    m.commit(request("C", 1.0, 4, 9))
    assert m.queue.as_list() == [4, 6, 9]
    tl = m.timeline(1.0)
    assert tl.is_full_at_pickup("C")
    assert approx(tl.pickup_time("C"), 47.064)
    assert approx(tl.dropoff_time("P1"), 20.331)
    assert approx(tl.dropoff_time("C"), 61.681)
    assert [floor for floor, _t in tl.stop_times()] == [4, 6, 9]  # the return is no stop yet
    ignored = m.timeline(1.0, use_capacity=False)  # as if C got in at the first visit
    assert ignored.is_full_at_pickup("C")
    assert approx(ignored.pickup_time("C"), 10.667)
    assert approx(ignored.dropoff_time("C"), 33.647)


def test_direction_aware_boarding_on_repeated_floor():
    # from 4 idle: X (8->10) gives [8, 10]; Y (8->2) gives [8, 10, 8, 2]
    # stop 8 (up):   0 + 7.6667 + 2 = 9.667 -> X boards (+1.2), Y does not; close -> 13.367
    # stop 10:       + 5.1640 + 2 = 20.531 -> X drops (+1.2); close -> 24.231
    # stop 8 (down): + 5.1640 + 2 = 31.395 -> Y boards
    m = model(initial_floor=4)
    m.commit(request("X", 0.0, 8, 10))
    m.commit(request("Y", 0.0, 8, 2))
    assert m.queue.as_list() == [8, 10, 8, 2]
    tl = m.timeline(0.0)
    assert approx(tl.pickup_time("X"), 9.667)
    assert approx(tl.dropoff_time("X"), 20.531)
    assert approx(tl.pickup_time("Y"), 31.395)


def test_request_ids_keep_commit_order():
    m = model(initial_floor=4)
    m.commit(request("X", 0.0, 8, 10))
    m.commit(request("Y", 0.0, 8, 2))
    m.commit(request("Z", 0.0, 5, 6))
    assert m.timeline(0.0).request_ids() == ["X", "Y", "Z"]


def test_stop_times_list_doors_open_per_stop():
    m = model()
    m.commit(request("R1", 3.1, 0, 7))
    stops = m.timeline(3.1).stop_times()
    assert [floor for floor, _t in stops] == [0, 7]
    assert approx(stops[0][1], 5.100) and approx(stops[1][1], 22.217)
