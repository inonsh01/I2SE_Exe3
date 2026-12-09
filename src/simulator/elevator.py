"""SimElevator: one simulated elevator, a state machine driven by events (research R3).

Handlers return the new events. Other effects go to `sink`: output rows (`row`), passengers who
could not board (`retry`) and state reports (`state_changed`).
Rules: D1 (LOOK, direction-aware), D2 (boarding times), D5 (capacity), D6 (doors-open times),
D7 (stop sequence), D8 (motion, joining a trip), D9 (reports), D19, D20.
"""
import math

from elevator_core.rules import DOWN, UP, LookQueue, MotionModel
from simulator.events import DoorsClosed, DoorsOpen, ElevatorArrive, FloorPass, PassengerDone
from simulator.kinematics import first_stoppable_floor, time_to_cover
from simulator.trip import DONE, ON_BOARD, RETRIED

IDLE = "idle"
MOVING = "moving"
OPENING = "opening"
TRANSFER = "transfer"
CLOSING = "closing"

EXIT = "exit"
BOARD = "board"


def draw_boarding_time(rng, boarding):
    """max(min, mean + std * z) with z from Box-Muller on rng.random() (D2, research R5)."""
    u1, u2 = rng.random(), rng.random()
    z = math.sqrt(-2.0 * math.log(1.0 - u1)) * math.cos(2.0 * math.pi * u2)
    return max(boarding["min"], boarding["mean"] + boarding["std"] * z)


class SimElevator:
    def __init__(self, spec, rng, sink):
        self.spec = spec
        self.motion = MotionModel(spec)
        self.rng = rng
        self.sink = sink
        self.floor = spec.initial_floor
        self.phase = IDLE
        self.queue = LookQueue()
        self.on_board = []
        self.waiting = []
        # the trip in progress (research R4)
        self.trip_from = None
        self.trip_start = None
        self.target = None
        self.token = 0
        # the stop in progress
        self.actions = []
        self.blocked = []
        self.room = 0

    @property
    def id(self):
        return self.spec.id

    # --- dispatch ------------------------------------------------------------------------

    def handle(self, event):
        if isinstance(event, FloorPass):
            return self.on_floor_pass(event)
        if isinstance(event, ElevatorArrive):
            return self.on_arrive(event)
        if isinstance(event, DoorsOpen):
            return self.on_doors_open(event)
        if isinstance(event, PassengerDone):
            return self.on_passenger_done(event)
        if isinstance(event, DoorsClosed):
            return self.on_doors_closed(event)
        raise TypeError("not an elevator event: %r" % (event,))

    # --- assignment -----------------------------------------------------------------------

    def assign(self, trip, now):
        """Take a newly assigned trip: insert its floors by LOOK and react (D1, D8, D19)."""
        trip.elevator_id = self.id
        self.waiting.append(trip)
        events = []
        if self.phase == MOVING:
            stoppable = first_stoppable_floor(self.motion, self.trip_from, self.target,
                                              now - self.trip_start)
            self._insert(trip, stoppable)
            if self.queue.next_stop() != self.target:
                events = self._retarget(now)
        elif self.phase == CLOSING and trip.src == self.floor and self._full():
            # D20: a full elevator does not reopen for a pickup at its own floor; seen from
            # just past this floor, the pickup falls on a later pass
            past = 0.5 if self.queue.direction == UP else -0.5
            self._insert(trip, self.floor + past)
        else:
            self._insert(trip, self.floor)
            if self.phase == IDLE:
                events = self._depart(now)
            elif self.phase == TRANSFER:
                self._join_open_doors(trip, now)
        self.sink.state_changed(self, now)
        return events

    def _insert(self, trip, reference_floor):
        """LOOK insertion, then make sure every waiting trip still has its pickup (D1)."""
        self.queue.insert_trip(trip.src, trip.dst, reference_floor)
        self.queue.repair([(t.src, t.dst) for t in self.waiting], reference_floor)

    def _full(self):
        return len(self.on_board) >= self.spec.max_persons

    def _join_open_doors(self, trip, now):
        """D19/D20: the doors are open at the trip's floor and it leaves in its direction."""
        if (trip.src == self.floor and self.queue.next_stop() == self.floor
                and self._leaving_direction() == trip.direction):
            self._admit(trip, now)

    # --- motion ---------------------------------------------------------------------------

    def _depart(self, now):
        """Start toward the queue head, or become idle if there is none."""
        target = self.queue.next_stop()
        if target is None:
            self.phase = IDLE
            return []
        self.phase = MOVING
        self.token += 1
        self.trip_from = self.floor
        self.trip_start = now
        self.target = target
        return self._motion_events(now)

    def _retarget(self, now):
        """The queue head became a closer floor: the trip is now trip_from -> new head (R4)."""
        self.token += 1
        self.target = self.queue.next_stop()
        return self._motion_events(now)

    def _motion_events(self, now):
        """FloorPass for every floor not yet passed before the target, and the arrival."""
        start, target = self.trip_from, self.target
        distance = abs(target - start)
        step = 1 if target > start else -1
        events = []
        floor = self.floor + step
        while distance and (floor - target) * step < 0:
            t = self.trip_start + time_to_cover(self.motion, distance, abs(floor - start))
            events.append(FloorPass(max(t, now), self.id, floor, self.token))
            floor += step
        arrive = self.trip_start + self.motion.travel_time(distance)
        events.append(ElevatorArrive(max(arrive, now), self.id, self.token))
        return events

    def on_floor_pass(self, event):
        if event.token != self.token:
            return []
        self.floor = event.floor
        self.sink.state_changed(self, event.time)
        return []

    def on_arrive(self, event):
        if event.token != self.token:
            return []
        self.floor = self.target
        self.phase = OPENING
        self.sink.state_changed(self, event.time)
        return [DoorsOpen(event.time + self.spec.door_open_s, self.id)]

    # --- the stop (D6, D7) ----------------------------------------------------------------

    def _leaving_direction(self):
        """Direction from this stop (queue head) toward the next stop, or None."""
        stops = self.queue.stops
        if len(stops) < 2 or stops[1] == stops[0]:
            return None
        return UP if stops[1] > stops[0] else DOWN

    def on_doors_open(self, event):
        now, here = event.time, self.floor
        self.phase = TRANSFER
        leaving = self._leaving_direction()
        exits = [t for t in self.on_board if t.dst == here]
        for t in exits:
            self.sink.row("DROPOFF", t, now, here)
        self.actions = [(EXIT, t) for t in exits]
        self.room = self.spec.max_persons - (len(self.on_board) - len(exits))
        for t in self.waiting:
            if t.src == here and t.direction == leaving:
                self._admit(t, now)
        return self._next_action(now)

    def _admit(self, trip, now):
        """Board if there is room (PICKUP row now), otherwise mark as blocked (D4, D5)."""
        if self.room > 0:
            self.room -= 1
            self.sink.row("PICKUP", trip, now, self.floor)
            self.actions.append((BOARD, trip))
        else:
            self.blocked.append(trip)

    def _next_action(self, now):
        if not self.actions:
            return self._begin_closing(now)
        kind, trip = self.actions[0]
        if kind == BOARD:
            trip.boarding_time = draw_boarding_time(self.rng, self.spec.boarding)
        return [PassengerDone(now + trip.boarding_time, self.id)]

    def on_passenger_done(self, event):
        kind, trip = self.actions.pop(0)
        if kind == EXIT:
            self.on_board.remove(trip)
            trip.status = DONE
        else:
            self.waiting.remove(trip)
            self.on_board.append(trip)
            trip.status = ON_BOARD
        return self._next_action(event.time)

    def _begin_closing(self, now):
        """Transfers done: the stop leaves the queue and blocked passengers retry (D20)."""
        self.phase = CLOSING
        self.queue.pop()
        blocked, self.blocked = self.blocked, []
        for trip in blocked:
            self.waiting.remove(trip)
            trip.status = RETRIED
            self.sink.retry(trip, now)
        self.sink.state_changed(self, now)
        return [DoorsClosed(now + self.spec.door_close_s, self.id)]

    def on_doors_closed(self, event):
        return self._depart(event.time)

    # --- reports (D9, D5) -----------------------------------------------------------------

    def to_state(self, now):
        persons = len(self.on_board)
        return {
            "elevator_id": self.id,
            "time_s": now,
            "floor": self.floor,
            "queue": self.queue.as_list(),
            "persons": persons,
            "load_kg": round(persons * self.spec.max_weight_kg / self.spec.max_persons, 3),
        }
