"""Replay timeline: where every elevator is, and who waits and rides, at any time (D15, D22).

Stops come from PICKUP/DROPOFF rows; trips between them are rebuilt from the motion model (D8):
arrival = doors-open time - door_open_s, departure = next arrival - trip time. Every query is a
binary search over precomputed segments (research R1, R2). No pygame here.
"""
import bisect

from analysis.run import link
from elevator_core.rules import ElevatorSpec, MotionModel

TAIL_S = 5.0  # the replay runs this long after the last event (D22)


class Stop:
    def __init__(self, floor, arrive, open_):
        self.floor, self.arrive, self.open, self.depart = floor, arrive, open_, None


class Trip:
    def __init__(self, from_floor, to_floor, depart, arrive, motion):
        self.from_floor, self.to_floor = from_floor, to_floor
        self.depart, self.arrive = depart, arrive
        self.motion = motion
        full = motion.travel_time(to_floor - from_floor)
        # D22: an impossible file squeezes the trip instead of going back in time
        self.scale = full / (arrive - depart) if arrive - depart < full and arrive > depart else 1.0

    def position(self, t):
        if self.arrive <= self.depart:
            return float(self.to_floor)
        elapsed = (t - self.depart) * self.scale
        return self.motion.position_at(self.from_floor, self.to_floor, elapsed)


class ElevatorTrack:
    """One elevator's segments (stops and trips) in time order."""

    def __init__(self, spec, rows):
        self.spec = spec
        self.motion = MotionModel(spec)
        self.stops = self._stops(rows)
        self.trips = []
        floor, previous = spec.initial_floor, None
        for stop in self.stops:  # consecutive stops are on different floors (merged in _stops)
            if stop.floor != floor:
                depart = stop.arrive - self.motion.travel_time(stop.floor - floor)
                if previous is not None:
                    depart = max(depart, previous.open)
                    previous.depart = depart
                self.trips.append(Trip(floor, stop.floor, depart, stop.arrive, self.motion))
            floor, previous = stop.floor, stop
        self._stop_starts = [s.arrive for s in self.stops]
        self._trip_starts = [t.depart for t in self.trips]

    def _stops(self, rows):
        groups = {}
        for r in rows:
            groups.setdefault(round(r["time_s"], 3), set()).add(r["floor"])
        stops = []
        for time in sorted(groups):
            for floor in sorted(groups[time]):
                if stops and stops[-1].floor == floor:
                    continue  # a later group at the same stop (D22)
                stops.append(Stop(floor, time - self.spec.door_open_s, time))
        return stops

    def _trip_at(self, t):
        i = bisect.bisect_right(self._trip_starts, t) - 1
        if i >= 0 and t < self.trips[i].arrive:
            return self.trips[i]
        return None

    def _stop_at(self, t):
        i = bisect.bisect_right(self._stop_starts, t) - 1
        return self.stops[i] if i >= 0 else None

    def position(self, t):
        trip = self._trip_at(t)
        if trip:
            return trip.position(t)
        stop = self._stop_at(t)
        return float(stop.floor) if stop else float(self.spec.initial_floor)

    def doors(self, t):
        if self._trip_at(t):
            return "moving", 0.0
        stop = self._stop_at(t)
        if stop is None or (stop.depart is not None and t >= stop.depart):
            return "idle", 0.0
        if t < stop.open:
            return "opening", (t - stop.arrive) / self.spec.door_open_s
        if stop.depart is None:
            return "open", 1.0
        closing = max(stop.open, stop.depart - self.spec.door_close_s)
        if t < closing:
            return "open", 1.0
        return "closing", (stop.depart - t) / (stop.depart - closing)


class _Intervals:
    """Count how many [start, end) intervals contain t."""

    def __init__(self, intervals):
        self.starts = sorted(s for s, _ in intervals)
        self.ends = sorted(e for _, e in intervals)

    def count(self, t):
        return bisect.bisect_right(self.starts, t) - bisect.bisect_right(self.ends, t)


class ReplayTimeline:
    def __init__(self, config, rows):
        self.config = config
        rows = sorted(rows, key=lambda r: r["time_s"])
        last = rows[-1]["time_s"] if rows else 0.0
        self.duration = last + TAIL_S
        self.tracks = {}
        for e in config["building"]["elevators"]:
            mine = [r for r in rows if r["elevator_id"] == e["id"] and r["event"] != "ASSIGN"]
            self.tracks[e["id"]] = ElevatorTrack(ElevatorSpec.from_dict(e), mine)

        journeys = [j for j in link(rows) if j.assign_time is not None]
        self.passengers = len(journeys)
        waiting = {}
        for j in journeys:
            end = j.pickup_time if j.pickup_time is not None else float("inf")
            waiting.setdefault(j.src, []).append((j.assign_time, end))
        self._waiting = {floor: _Intervals(v) for floor, v in waiting.items()}
        riding = {}
        for j in journeys:
            for a in j.attempts:
                if "PICKUP" in a.events:
                    end = a.time("DROPOFF") if "DROPOFF" in a.events else float("inf")
                    elevator = a.events["PICKUP"]["elevator_id"]
                    riding.setdefault(elevator, []).append((a.time("PICKUP"), end))
        self._riding = {e: _Intervals(v) for e, v in riding.items()}
        self._dropoffs = sorted(j.dropoff_time for j in journeys if j.delivered)
        picked = sorted((j.pickup_time, j.pickup_time - j.assign_time)
                        for j in journeys if j.pickup_time is not None)
        self._pickups = [p for p, _ in picked]
        self._wait_sums = [0.0]
        for _, w in picked:
            self._wait_sums.append(self._wait_sums[-1] + w)

    def elevator_position(self, elevator_id, t):
        return self.tracks[elevator_id].position(t)

    def door_state(self, elevator_id, t):
        return self.tracks[elevator_id].doors(t)

    def waiting_at(self, floor, t):
        intervals = self._waiting.get(floor)
        return intervals.count(t) if intervals else 0

    def onboard(self, elevator_id, t):
        intervals = self._riding.get(elevator_id)
        return intervals.count(t) if intervals else 0

    def delivered_by(self, t):
        return bisect.bisect_right(self._dropoffs, t)

    def average_wait_by(self, t):
        n = bisect.bisect_right(self._pickups, t)
        return self._wait_sums[n] / n if n else None
