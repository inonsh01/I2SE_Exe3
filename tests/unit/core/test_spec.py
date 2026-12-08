"""ElevatorSpec (FR-009). MicroPython-compatible style."""
from elevator_core.rules import ElevatorSpec

E1 = {
    "id": "E1", "floors": {"min": -2, "max": 20}, "initial_floor": 0,
    "max_weight_kg": 1000, "max_persons": 13, "door_open_s": 2.0, "door_close_s": 2.5,
    "max_speed_floors_per_s": 0.8, "acceleration_floors_per_s2": 0.3,
    "boarding_time_s": {"mean": 1.2, "std": 0.3, "min": 0.3},
}
E2 = {
    "id": "E2", "floors": [0, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20], "initial_floor": 10,
    "max_weight_kg": 1600, "max_persons": 20, "door_open_s": 1.8, "door_close_s": 2.2,
    "max_speed_floors_per_s": 1.2, "acceleration_floors_per_s2": 0.4,
    "boarding_time_s": {"mean": 1.0, "std": 0.2, "min": 0.3},
}


def test_from_dict_maps_every_field():
    s = ElevatorSpec.from_dict(E1)
    assert s.id == "E1"
    assert s.floors == set(range(-2, 21))
    assert s.initial_floor == 0
    assert s.max_persons == 13
    assert s.max_weight_kg == 1000
    assert s.door_open_s == 2.0
    assert s.door_close_s == 2.5
    assert s.max_speed == 0.8
    assert s.acceleration == 0.3
    assert s.boarding == {"mean": 1.2, "std": 0.3, "min": 0.3}


def test_serves_with_gaps():
    s = ElevatorSpec.from_dict(E2)
    assert s.serves(0)
    assert s.serves(15)
    assert not s.serves(5)
    assert not s.serves(-1)


def test_serves_basement_in_range():
    assert ElevatorSpec.from_dict(E1).serves(-2)
