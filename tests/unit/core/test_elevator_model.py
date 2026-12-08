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
