"""LiveTimeline: answers the replay timeline's queries from a LiveFeed (013 research R1), so the
replay's BuildingView draws a run while it happens. No pygame."""
from elevator_core.rules import ElevatorSpec, MotionModel
from gui.timeline import TAIL_S
from simulator.elevator import CLOSING, MOVING, OPENING, TRANSFER


class LiveTimeline:
    def __init__(self, feed):
        self.feed = feed
        self.config = feed.config
        self.specs = {e["id"]: ElevatorSpec.from_dict(e) for e in feed.config["building"]["elevators"]}
        self.motion = {i: MotionModel(s) for i, s in self.specs.items()}
        self.passengers = feed.total_requests

    @property
    def duration(self):
        if self.feed.end_time is not None:
            return self.feed.end_time + TAIL_S
        return self.feed.horizon

    def elevator_position(self, elevator_id, t):
        s = self.feed.latest(elevator_id, t)
        if s is None:
            return float(self.specs[elevator_id].initial_floor)
        if s.phase == MOVING:
            return self.motion[elevator_id].position_at(s.trip_from, s.target, t - s.trip_start)
        return float(s.floor)

    def door_state(self, elevator_id, t):
        s = self.feed.latest(elevator_id, t)
        if s is None:
            return "idle", 0.0
        spec = self.specs[elevator_id]
        if s.phase == MOVING:
            return "moving", 0.0
        if s.phase == OPENING:
            return "opening", min(1.0, (t - s.time) / spec.door_open_s)
        if s.phase == TRANSFER:
            return "open", 1.0
        if s.phase == CLOSING:
            return "closing", max(0.0, 1.0 - (t - s.time) / spec.door_close_s)
        return "idle", 0.0

    def waiting_at(self, floor, t):
        total = 0
        for elevator_id in self.specs:
            s = self.feed.latest(elevator_id, t)
            if s is not None:
                total += s.waiting.get(floor, 0)
        return total

    def onboard(self, elevator_id, t):
        s = self.feed.latest(elevator_id, t)
        return s.onboard if s is not None else 0

    def delivered_by(self, t):
        return self.feed.delivered_by(t)

    def average_wait_by(self, t):
        return self.feed.average_wait_by(t)
