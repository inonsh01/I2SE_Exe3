"""ElevatorModel (FR-003..FR-005, research R3, R6). MicroPython-compatible style."""
from alloc_fixtures import elevator, state
from elevator_core.allocation import ElevatorModel
from elevator_core.rules import DOWN, IDLE, UP, ElevatorSpec


def model(**kw):
    return ElevatorModel(ElevatorSpec.from_dict(elevator("E1", **kw)))


# --- basic -------------------------------------------------------------------

def test_new_model_starts_at_initial_floor():
    m = model(initial_floor=3)
    assert m.floor == 3
    assert m.time == 0.0
    assert m.queue.as_list() == []
    assert m.passengers == []
    assert m.persons is None


def test_sync_replaces_floor_time_queue_and_infers_direction():
    m = model()
    m.sync(state("E1", 4.0, 2, [5]))
    assert (m.floor, m.time, m.queue.as_list(), m.queue.direction) == (2, 4.0, [5], UP)
    m.sync(state("E1", 5.0, 4, [1]))
    assert m.queue.direction == DOWN
    m.sync(state("E1", 6.0, 4, [4, 9]))
    assert m.queue.direction == UP
    m.sync(state("E1", 7.0, 9, []))
    assert m.queue.direction == IDLE


def test_sync_stores_persons_when_present():
    m = model()
    m.sync(state("E1", 1.0, 0, [], persons=3))
    assert m.persons == 3
    m.sync(state("E1", 2.0, 0, []))
    assert m.persons is None


# --- passengers (FR-003..FR-005, research R3) -------------------------------------

from alloc_fixtures import request  # noqa: E402


def ids(m):
    return [p.request_id for p in m.passengers]


def statuses(m):
    return [(p.request_id, p.status) for p in m.passengers]


def test_commit_inserts_trip_and_adds_waiting_passenger():
    m = model()
    m.sync(state("E1", 0.0, 4, [7, 10]))
    m.commit(request("A", 0.0, 8, 2))
    assert m.queue.as_list() == [7, 10, 8, 2]
    p = m.passengers[0]
    assert (p.request_id, p.src, p.dst, p.direction, p.status) == ("A", 8, 2, DOWN, "waiting")


def test_with_request_returns_a_copy():
    m = model()
    m.commit(request("A", 0.0, 0, 5))
    before = m.timeline(0.0).dropoff_time("A")
    trial = m.with_request(request("B", 0.0, 2, 9))
    assert trial.queue.as_list() == [0, 2, 5, 9]
    assert ids(trial) == ["A", "B"]
    trial.passengers[0].status = "on_board"
    assert m.queue.as_list() == [0, 5]
    assert ids(m) == ["A"]
    assert m.passengers[0].status == "waiting"
    assert m.timeline(0.0).dropoff_time("A") == before


def _down_passenger_model():
    m = model()
    m.sync(state("E1", 0.0, 4, [7, 10]))
    m.commit(request("A", 0.0, 8, 2))  # queue [7, 10, 8, 2]
    return m


def test_sync_passing_a_stop_keeps_passenger_waiting():
    m = _down_passenger_model()
    m.sync(state("E1", 5.0, 7, [10, 8, 2]))  # served [7]
    assert statuses(m) == [("A", "waiting")]


def test_sync_boards_when_leaving_in_own_direction():
    m = _down_passenger_model()
    m.sync(state("E1", 20.0, 8, [2]))  # served [7, 10, 8]; leaves 8 toward 2 (down)
    assert statuses(m) == [("A", "on_board")]
    assert m.passengers[0].pickup_time == 20.0


def test_sync_does_not_board_opposite_direction_passenger():
    m = model(initial_floor=4)
    m.commit(request("B", 0.0, 8, 10))
    m.commit(request("C", 0.0, 8, 2))  # queue [8, 10, 8, 2]
    m.sync(state("E1", 10.0, 8, [10, 8, 2]))  # served first 8, leaving up
    assert statuses(m) == [("B", "on_board"), ("C", "waiting")]
    m.sync(state("E1", 20.0, 10, [8, 2]))  # served 10: B leaves
    assert statuses(m) == [("C", "waiting")]


def test_sync_persons_correction_removes_latest_boarders():
    m = model()
    m.commit(request("P1", 0.0, 0, 6))
    m.commit(request("P2", 0.0, 0, 6))
    m.sync(state("E1", 1.0, 0, [6], persons=1))  # only one got in: P2 will retry (D4)
    assert statuses(m) == [("P1", "on_board")]


def test_sync_fallback_and_stale_passenger():
    # the reported queue is not a suffix of [5, 9] (another simulator's order):
    # served = floors missing from the new queue; A's dst 9 is gone -> A is dropped
    m = model()
    m.commit(request("A", 0.0, 5, 9))
    m.sync(state("E1", 3.0, 2, [5, 7]))
    assert ids(m) == []


def test_on_board_count_prefers_reported_persons():
    m = model()
    m.commit(request("A", 0.0, 0, 6))
    m.sync(state("E1", 1.0, 0, [6]))
    assert m.on_board_count() == 1
    m.sync(state("E1", 2.0, 1, [6], persons=4))
    assert m.on_board_count() == 4
