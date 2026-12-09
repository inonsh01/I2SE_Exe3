"""Shared helpers for the simulator tests (pytest only)."""
import copy
import heapq
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = json.loads((REPO / "contracts" / "example.config.json").read_text())


def example(std=None):
    """A deep copy of the contract example, optionally with every boarding std replaced."""
    config = copy.deepcopy(EXAMPLE)
    if std is not None:
        for elevator in config["building"]["elevators"]:
            elevator["boarding_time_s"]["std"] = std
    return config


def lift(id="E1", floors=None, initial_floor=0, max_persons=13, std=0.0):
    return {
        "id": id,
        "floors": floors if floors is not None else {"min": -2, "max": 20},
        "initial_floor": initial_floor,
        "max_weight_kg": 1000,
        "max_persons": max_persons,
        "door_open_s": 2.0,
        "door_close_s": 2.5,
        "max_speed_floors_per_s": 0.8,
        "acceleration_floors_per_s2": 0.3,
        "boarding_time_s": {"mean": 1.2, "std": std, "min": 0.3},
    }


def building(*elevators, floors=None, seed=42):
    return {"seed": seed, "building": {"name": "Test",
                                       "floors": floors or {"min": -2, "max": 20},
                                       "elevators": list(elevators)}}


class RecordingSink:
    """Collects what a SimElevator reports."""

    def __init__(self):
        self.rows = []      # (event, request_id, time, floor)
        self.retries = []   # (request_id, time)
        self.states = []    # ElevatorState dicts

    def row(self, event, trip, time, floor):
        self.rows.append((event, trip.request_id, time, floor))

    def retry(self, trip, time):
        self.retries.append((trip.request_id, time))

    def state_changed(self, elevator, time):
        self.states.append(elevator.to_state(time))

    def times(self, event, request_id):
        return [t for e, r, t, _ in self.rows if e == event and r == request_id]


class Driver:
    """A tiny event loop for one elevator: schedule its events and run them in order."""

    def __init__(self, elevator):
        self.elevator = elevator
        self.heap = []
        self.seq = 0
        self.now = 0.0

    def add(self, events):
        for event in events:
            heapq.heappush(self.heap, (event.time, self.seq, event))
            self.seq += 1

    def assign(self, trip, now):
        self.run(until=now)
        self.now = now
        self.add(self.elevator.assign(trip, now))

    def run(self, until=None):
        while self.heap and (until is None or self.heap[0][0] <= until):
            time, _, event = heapq.heappop(self.heap)
            self.now = time
            self.add(self.elevator.handle(event))
        if until is not None:
            self.now = until
