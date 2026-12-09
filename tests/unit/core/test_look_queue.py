"""LookQueue with direction-aware pickups (FR-013, FR-014, D1, research R8).
MicroPython-compatible style."""
from elevator_core.rules import DOWN, IDLE, UP, LookQueue


def going_up_from_4():
    return LookQueue([7, 10], UP)


def test_opposite_direction_pickup_waits_for_the_down_pass():
    q = going_up_from_4()
    q.insert_trip(8, 2, 4)
    assert q.as_list() == [7, 10, 8, 2]


def test_same_direction_ahead_joins_current_pass():
    q = going_up_from_4()
    q.insert_trip(5, 9, 4)
    assert q.as_list() == [5, 7, 9, 10]


def test_same_direction_behind_waits_for_next_up_pass():
    q = going_up_from_4()
    q.insert_trip(2, 6, 4)
    assert q.as_list() == [7, 10, 2, 6]


def test_existing_floor_is_not_duplicated():
    q = going_up_from_4()
    q.insert_trip(7, 9, 4)
    assert q.as_list() == [7, 9, 10]


def test_down_pickup_above_last_stop_extends_the_turn():
    q = going_up_from_4()
    q.insert_trip(12, 11, 4)
    assert q.as_list() == [7, 10, 12, 11]


def test_down_trip_joins_existing_down_pass():
    q = LookQueue([7, 10, 5], UP)
    q.insert_trip(8, 3, 4)
    assert q.as_list() == [7, 10, 8, 5, 3]


def test_idle_takes_direction_toward_pickup():
    q = LookQueue()
    assert q.direction == IDLE
    q.insert_trip(8, 2, 4)
    assert q.as_list() == [8, 2]
    assert q.direction == UP
    q2 = LookQueue()
    q2.insert_trip(1, 6, 4)
    assert q2.as_list() == [1, 6]
    assert q2.direction == DOWN


def test_idle_at_pickup_takes_trip_direction():
    q = LookQueue()
    q.insert_trip(4, 0, 4)
    assert q.as_list() == [4, 0]
    assert q.direction == DOWN


def test_pickup_always_before_dropoff():
    q = going_up_from_4()
    for src, dst in ((9, 3), (6, 8), (1, 5), (11, 0)):
        q.insert_trip(src, dst, 4)
    stops = q.as_list()
    for src, dst in ((9, 3), (6, 8), (1, 5), (11, 0)):
        assert src in stops and dst in stops
        assert stops.index(src) < len(stops) - 1 - stops[::-1].index(dst)


def test_negative_floors():
    q = LookQueue([-1], DOWN)
    q.insert_trip(-2, 3, 0)
    assert q.as_list() == [-1, -2, 3]


def test_next_stop_and_pop_update_direction():
    q = LookQueue([10, 8, 2], UP)
    assert q.next_stop() == 10
    assert q.pop() == 10
    assert q.direction == DOWN
    assert q.pop() == 8
    assert q.direction == DOWN
    assert q.pop() == 2
    assert q.direction == IDLE
    assert q.next_stop() is None


def test_pop_turning_back_up():
    q = LookQueue([1, 5], DOWN)
    q.pop()
    assert q.direction == UP


def test_as_list_returns_a_copy():
    q = going_up_from_4()
    stops = q.as_list()
    stops.append(99)
    assert q.as_list() == [7, 10]


def test_direction_from_current_floor():
    q = going_up_from_4()
    assert q.direction_from(4) == UP
    assert q.direction_from(8.5) == DOWN
    assert LookQueue().direction_from(3) == IDLE


# --- turning-point pickups survive later insertions (found in feature 005) ----------------

def test_serves_checks_direction_and_order():
    q = LookQueue([5, 8, 10, 0], UP)
    assert q.serves(10, 0)          # turning point at 10, then down to 0
    assert q.serves(5, 8)
    assert not q.serves(8, 5)       # 8 is passed going up only
    assert not q.serves(10, 13)     # never leaves 10 going up


def test_extending_a_pass_breaks_a_turning_pickup_and_repair_restores_it():
    q = LookQueue([5, 8], UP)
    q.insert_trip(10, 0, 0)         # down pickup at the turning point
    assert q.as_list() == [5, 8, 10, 0]
    q.insert_trip(9, 13, 0)         # extends the up pass beyond 10
    assert q.as_list() == [5, 8, 9, 10, 13, 0]
    assert not q.serves(10, 0)      # 10 is now passed going up only
    q.repair([(10, 0), (9, 13)], 0)
    assert q.serves(10, 0) and q.serves(9, 13)
    assert q.as_list() == [5, 8, 9, 10, 13, 10, 0]


def test_repair_leaves_a_served_queue_alone():
    q = LookQueue([7, 10, 8, 2], UP)
    q.repair([(8, 2), (7, 10)], 4)
    assert q.as_list() == [7, 10, 8, 2]
