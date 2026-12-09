"""RequestGenerator: Poisson arrivals with a seeded RNG (research R2, R3, R5).

Only `Random.random()` is used, so the output is the same on every Python version (research R2).
"""
import math
import random

from generator.patterns import TripTable, pattern_for


class RequestGenerator:
    """Generate contract Request dicts for one building (data-model.md RequestGenerator)."""

    def __init__(self, config, pattern=None, duration_s=3600, rate_per_min=None):
        self.config = config
        metadata = config["building"].get("metadata") or {}
        self.pattern = pattern if pattern is not None else pattern_for(metadata.get("building_type"))
        self.duration_s = duration_s
        self.rate_per_min = rate_per_min if rate_per_min is not None else 10.0

    def generate(self):
        """Return R1..Rn with strictly increasing 3-decimal times in [0, duration] (research R3)."""
        rng = random.Random(self.config["seed"])
        trips = TripTable(self.config)
        rate_per_s = self.rate_per_min / 60.0
        requests = []
        t = 0.0
        previous = None
        while True:
            t += -math.log(1.0 - rng.random()) / rate_per_s
            if t > self.duration_s:
                break
            time_s = round(t, 3)
            if previous is not None and time_s <= previous:
                time_s = round(previous + 0.001, 3)
            if time_s > self.duration_s:
                break
            src, dst = self.pattern.pick_trip(rng.random(), rng.random(), trips)
            requests.append({"request_id": f"R{len(requests) + 1}", "time_s": time_s,
                             "src": src, "dst": dst})
            previous = time_s
        return requests
