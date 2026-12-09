"""Random valid contract configs from a seed, for the invariant runs (006 US4, research R6)."""
import random

from generator import PATTERNS

BUILDING_TYPES = ["office", "residential", "hotel", "hospital", "mixed"]


def _elevator(rng, index, low, high):
    kind = rng.choice(["all", "range", "zone"])
    if kind == "all":
        floors, served = {"min": low, "max": high}, list(range(low, high + 1))
    elif kind == "range":
        top = rng.randint(min(high, 3), high)
        floors, served = {"min": low, "max": top}, list(range(low, top + 1))
    else:  # lobby plus an express zone
        start = rng.randint(1, max(1, high - 3))
        zone = list(range(start, rng.randint(start + 1, high) + 1))
        served = sorted(set([0] + zone))
        floors = served
    persons = rng.randint(4, 20)
    mean = round(rng.uniform(0.8, 1.5), 2)
    return {
        "id": "E%d" % (index + 1),
        "floors": floors,
        "initial_floor": rng.choice(served),
        "max_weight_kg": persons * 75,
        "max_persons": persons,
        "door_open_s": round(rng.uniform(1.5, 3.0), 2),
        "door_close_s": round(rng.uniform(1.5, 3.0), 2),
        "max_speed_floors_per_s": round(rng.uniform(0.5, 2.5), 2),
        "acceleration_floors_per_s2": round(rng.uniform(0.3, 1.2), 2),
        "boarding_time_s": {"mean": mean, "std": round(rng.uniform(0.0, 0.4), 2), "min": 0.3},
    }


def scenario(seed):
    """(config, pattern name, duration_s, algorithm name) for one seed."""
    rng = random.Random(seed)
    low, high = rng.randint(-3, 0), rng.randint(5, 24)
    config = {
        "seed": seed,
        "building": {
            "name": "Random tower %d" % seed,
            "floors": {"min": low, "max": high},
            "metadata": {"building_type": rng.choice(BUILDING_TYPES), "lobby_floor": 0,
                         "occupants": rng.randint(150, 1500)},
            "elevators": [_elevator(rng, i, low, high) for i in range(rng.randint(2, 4))],
        },
    }
    pattern = rng.choice(sorted(PATTERNS))
    duration = rng.choice([120, 300, 600])
    algorithm = "smart" if seed % 2 == 0 else "nearest"
    return config, pattern, duration, algorithm
