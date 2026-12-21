"""Helpers for the live tests: a fake wall clock, a flaky link, and a paced run (no waiting)."""
import json
from pathlib import Path

from elevator_core.allocation import SmartAllocator
from generator import PATTERNS, RequestGenerator
from live.clock import LiveClock
from live.feed import LiveFeed
from live.simulation import LiveSimulation
from simulator.links import InProcessAlgorithmLink
from simulator.simulation import Simulation

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = json.loads((REPO / "contracts" / "example.config.json").read_text())


class FakeWall:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += max(s, 1e-4)


class FlakyLink(InProcessAlgorithmLink):
    """Fails the listed request ids with a reason, like a timeout from the board."""

    def __init__(self, fail=(), reason="timeout: no response within 5 s", on_request=None):
        InProcessAlgorithmLink.__init__(self, SmartAllocator())
        self.fail, self.reason, self.on_request = set(fail), reason, on_request

    def request(self, request):
        if self.on_request:
            self.on_request(request)
        if request["request_id"] in self.fail:
            self.last_error = self.reason
            return None
        return InProcessAlgorithmLink.request(self, request)


def requests(pattern="up_peak", duration=120, rate=None):
    return RequestGenerator(EXAMPLE, pattern=PATTERNS[pattern], duration_s=duration,
                            rate_per_min=rate).generate()


def live_run(tmp_path, reqs, link, speed=50, stop_after=None):
    wall = FakeWall()
    clock = LiveClock(speed, wall=wall)
    feed = LiveFeed(EXAMPLE, reqs)
    sim = LiveSimulation(EXAMPLE, reqs, link, tmp_path / "live.csv", tmp_path / "live.log", clock,
                         feed, sleep=wall.sleep)
    if stop_after is not None:
        sim.stopped = lambda: len(feed.decisions) >= stop_after
    result = sim.run()
    return sim, feed, clock, result


def normal_run(tmp_path, reqs, link):
    return Simulation(EXAMPLE, reqs, link, tmp_path / "normal.csv", tmp_path / "normal.log").run()
