"""Allocation: the Allocator interface, the algorithm's elevator model, timelines, cost,
and the two algorithms (smart marginal cost and the nearest-elevator baseline).

MicroPython-compatible (D11): plain classes, no copy/abc/dataclasses, no reliance on dict order.
Design: decisions A1-A5, D1 (LOOK, direction-aware pickups), D5 (capacity), D6 (doors-open
times), D7 (stop sequence), D8 (motion), D9 (state reports), D13, D19;
allocation-method.md; specs/002-allocation-core/research.md R2-R6.
"""
from elevator_core.rules import DOWN, IDLE, UP, ElevatorSpec, LookQueue, MotionModel


class Allocator:
    """Base class for allocation algorithms. Subclasses override all three methods."""

    def on_config(self, config):
        """Called once with the SimulationConfig dict."""
        raise NotImplementedError

    def on_state(self, state):
        """Called with each ElevatorState dict."""
        raise NotImplementedError

    def on_request(self, request):
        """Called with each Request dict. Returns the chosen elevator_id (str)."""
        raise NotImplementedError


def infer_direction(floor, queue):
    """Direction of travel from the reported floor and queue (D9)."""
    for stop in queue:
        if stop > floor:
            return UP
        if stop < floor:
            return DOWN
    return IDLE


class ElevatorModel:
    """The algorithm's prediction of one elevator, corrected by every ElevatorState."""

    def __init__(self, spec, motion=None):
        self.spec = spec
        self.motion = motion if motion is not None else MotionModel(spec)
        self.floor = spec.initial_floor
        self.time = 0.0
        self.queue = LookQueue()
        self.passengers = []
        self.persons = None

    def sync(self, state):
        """Replace floor, time and queue with the reported values (D9)."""
        new = list(state["queue"])
        self.floor = state["floor"]
        self.time = float(state["time_s"])
        self.persons = state.get("persons")
        self.queue = LookQueue(new, infer_direction(self.floor, new))


class _ModelBasedAllocator(Allocator):
    """Shared plumbing: one ElevatorModel per config elevator, in config order."""

    def __init__(self):
        self.models = None

    def on_config(self, config):
        self.models = [ElevatorModel(ElevatorSpec.from_dict(e))
                       for e in config["building"]["elevators"]]

    def on_state(self, state):
        for model in self._require_models():
            if model.spec.id == state["elevator_id"]:
                model.sync(state)
                return

    def _require_models(self):
        if self.models is None:
            raise RuntimeError("request or state received before the config")
        return self.models

    def _candidates(self, request):
        src, dst = request["src"], request["dst"]
        found = [m for m in self._require_models() if m.spec.serves(src) and m.spec.serves(dst)]
        if not found:
            raise ValueError("no elevator serves both floor " + str(src) + " and floor " + str(dst))
        return found


class NearestAllocator(_ModelBasedAllocator):
    """Baseline (A5): the serving elevator closest to src; ties by config order.
    Ignores capacity and delays to other passengers."""

    def on_request(self, request):
        best = None
        for model in self._candidates(request):
            distance = abs(model.floor - request["src"])
            if best is None or distance < best[0]:
                best = (distance, model)
        return best[1].spec.id


ALGORITHMS = {"nearest": NearestAllocator}
