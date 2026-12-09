"""without_trip: remove a trip's stops where no other passenger needs them (011 research R4)."""
from elevator_core.rules import DOWN, UP, LookQueue
from whatif.queue_ops import without_trip


def test_removes_both_stops_when_nobody_else_needs_them():
    q = LookQueue([5, 3, 8], DOWN)  # going down to 5 (a drop-off), then 3 -> 8 up
    new = without_trip(q, 3, 8, others=[], on_board_dsts=[5])
    assert new.as_list() == [5] and new.direction == DOWN


def test_keeps_a_pickup_another_passenger_needs():
    q = LookQueue([5, 3, 8, 10], DOWN)
    new = without_trip(q, 3, 8, others=[(3, 10)], on_board_dsts=[5])
    assert new.as_list() == [5, 3, 10]


def test_keeps_a_destination_someone_on_board_needs():
    q = LookQueue([5, 3, 8], DOWN)
    new = without_trip(q, 3, 8, others=[], on_board_dsts=[5, 8])
    assert new.as_list() == [5, 8]


def test_never_removes_the_next_stop():
    q = LookQueue([3, 8], UP)
    assert without_trip(q, 3, 8, others=[], on_board_dsts=[]).as_list() == [3]


def test_floor_on_two_passes_removes_the_right_one():
    # up to 9 (pickup 9 -> 5 at the turning point), down to 5, then up again to 7 for 5 -> 7
    q = LookQueue([6, 9, 5, 7], UP)
    new = without_trip(q, 9, 5, others=[(5, 7)], on_board_dsts=[6])
    assert new.as_list() == [6, 5, 7]
    assert new.serves(5, 7)


def test_every_other_trip_is_still_served():
    q = LookQueue([2, 6, 9, 4, 1], UP)
    others = [(6, 9), (9, 1), (4, 1)]
    new = without_trip(q, 2, 6, others=others, on_board_dsts=[])
    assert all(new.serves(s, d) for s, d in others)
    assert new.as_list()[0] == 2  # the head stays


def test_original_queue_is_not_changed():
    q = LookQueue([5, 3, 8], DOWN)
    without_trip(q, 3, 8, others=[], on_board_dsts=[5])
    assert q.as_list() == [5, 3, 8]
