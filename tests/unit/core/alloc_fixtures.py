"""Builders for contract messages used by the allocation tests (MicroPython-compatible, no I/O)."""


def elevator(id, floors=None, initial_floor=0, max_persons=13, v=0.8, a=0.3,
             door_open=2.0, door_close=2.5, boarding_mean=1.2):
    return {
        "id": id,
        "floors": floors if floors is not None else {"min": 0, "max": 20},
        "initial_floor": initial_floor,
        "max_weight_kg": 75.0 * max_persons,
        "max_persons": max_persons,
        "door_open_s": door_open,
        "door_close_s": door_close,
        "max_speed_floors_per_s": v,
        "acceleration_floors_per_s2": a,
        "boarding_time_s": {"mean": boarding_mean, "std": 0.0, "min": 0.3},
    }


def config(elevators, floors=None):
    return {
        "seed": 1,
        "building": {
            "name": "Test",
            "floors": floors if floors is not None else {"min": 0, "max": 20},
            "elevators": list(elevators),
        },
    }


def state(elevator_id, time_s, floor, queue, persons=None):
    msg = {"elevator_id": elevator_id, "time_s": time_s, "floor": floor, "queue": list(queue)}
    if persons is not None:
        msg["persons"] = persons
    return msg


def request(request_id, time_s, src, dst):
    return {"request_id": request_id, "time_s": time_s, "src": src, "dst": dst}


EXAMPLE_E1 = elevator("E1", floors={"min": -2, "max": 20})
EXAMPLE_E2 = {
    "id": "E2", "floors": [0, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20], "initial_floor": 10,
    "max_weight_kg": 1600, "max_persons": 20, "door_open_s": 1.8, "door_close_s": 2.2,
    "max_speed_floors_per_s": 1.2, "acceleration_floors_per_s2": 0.4,
    "boarding_time_s": {"mean": 1.0, "std": 0.2, "min": 0.3},
}
EXAMPLE_CONFIG = config([EXAMPLE_E1, EXAMPLE_E2], floors={"min": -2, "max": 20})
