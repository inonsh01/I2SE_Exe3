"""Shared elevator rules: floor sets, elevator specs, motion and the LOOK stop queue.

Runs unchanged on CPython and MicroPython (D11): plain classes, math and json only.
Design: decisions D1 (LOOK, direction-aware pickups), D8 (motion), D9 (direction),
low-level-design.md §1, research.md R6-R8.
"""
import math


def floors_from_contract(floors):
    """Return the set of integer floors described by a contract `Floors` value.

    `floors` is either {"min": a, "max": b} (inclusive range) or a list of floors.
    Input is assumed valid (validated by contract_io).
    """
    if isinstance(floors, dict):
        return set(range(floors["min"], floors["max"] + 1))
    return set(floors)


class ElevatorSpec:
    """Static data of one elevator, built from a contract `Elevator` dict. Treat as immutable."""

    def __init__(self, id, floors, initial_floor, max_persons, max_weight_kg,
                 door_open_s, door_close_s, max_speed, acceleration, boarding):
        self.id = id
        self.floors = floors
        self.initial_floor = initial_floor
        self.max_persons = max_persons
        self.max_weight_kg = max_weight_kg
        self.door_open_s = door_open_s
        self.door_close_s = door_close_s
        self.max_speed = max_speed
        self.acceleration = acceleration
        self.boarding = boarding

    @classmethod
    def from_dict(cls, elevator):
        return cls(
            elevator["id"],
            floors_from_contract(elevator["floors"]),
            elevator["initial_floor"],
            elevator["max_persons"],
            elevator["max_weight_kg"],
            elevator["door_open_s"],
            elevator["door_close_s"],
            elevator["max_speed_floors_per_s"],
            elevator["acceleration_floors_per_s2"],
            dict(elevator["boarding_time_s"]),
        )

    def serves(self, floor):
        return floor in self.floors


class MotionModel:
    """Trip time, position, speed and braking of one elevator (D8, research R7).

    Trapezoid profile when the distance allows reaching top speed (d >= v^2/a),
    otherwise triangle. Stateless: every method is a pure function of its arguments.
    """

    STOP_TOLERANCE = 1e-9

    def __init__(self, spec):
        self.v = spec.max_speed
        self.a = spec.acceleration
        self.full_speed_distance = self.v * self.v / self.a

    def travel_time(self, distance):
        d = abs(distance)
        if d <= 0:
            return 0.0
        if d >= self.full_speed_distance:
            return d / self.v + self.v / self.a
        return 2 * math.sqrt(d / self.a)

    def _covered_and_speed(self, d, elapsed):
        """Distance covered and speed after `elapsed` seconds of a trip of length d."""
        total = self.travel_time(d)
        if elapsed <= 0 or d <= 0:
            return 0.0, 0.0
        if elapsed >= total:
            return d, 0.0
        a = self.a
        if d >= self.full_speed_distance:
            t1 = self.v / a
            if elapsed < t1:
                return 0.5 * a * elapsed * elapsed, a * elapsed
            if elapsed < total - t1:
                return 0.5 * a * t1 * t1 + self.v * (elapsed - t1), self.v
        elif elapsed < total / 2:
            return 0.5 * a * elapsed * elapsed, a * elapsed
        rest = total - elapsed
        return d - 0.5 * a * rest * rest, a * rest

    def position_at(self, from_floor, to_floor, elapsed):
        """Fractional floor `elapsed` seconds after leaving from_floor toward to_floor."""
        covered, _ = self._covered_and_speed(abs(to_floor - from_floor), elapsed)
        if to_floor >= from_floor:
            return from_floor + covered
        return from_floor - covered

    def speed_at(self, from_floor, to_floor, elapsed):
        """Speed (floors/s, >= 0) `elapsed` seconds into the trip."""
        _, speed = self._covered_and_speed(abs(to_floor - from_floor), elapsed)
        return speed

    def braking_distance(self, speed):
        return speed * speed / (2 * self.a)

    def can_stop_at(self, from_floor, to_floor, elapsed, floor):
        """True if `floor` is ahead in the direction of travel and the elevator can still
        brake before it."""
        position = self.position_at(from_floor, to_floor, elapsed)
        ahead = floor - position if to_floor >= from_floor else position - floor
        if ahead < 0:
            return False
        braking = self.braking_distance(self.speed_at(from_floor, to_floor, elapsed))
        return ahead >= braking - self.STOP_TOLERANCE


UP = "up"
DOWN = "down"
IDLE = "idle"


def _flip(direction):
    return DOWN if direction == UP else UP


def _ahead_or_at(floor, start, direction):
    """True if `floor` is at `start` or further along `direction`."""
    return floor >= start if direction == UP else floor <= start


class LookQueue:
    """An elevator's ordered stops under LOOK, with direction-aware pickups (D1, research R8).

    `stops` is exactly the contract ElevatorState.queue. The order is read as a series of
    passes: maximal runs in one direction, starting from the current floor and direction.
    A passenger is picked up only on a pass in their own direction of travel, or at the
    turning point where the elevator reverses into their direction.
    """

    def __init__(self, stops=None, direction=IDLE):
        self.stops = list(stops) if stops else []
        self.direction = direction if self.stops else IDLE

    def next_stop(self):
        return self.stops[0] if self.stops else None

    def pop(self):
        """Remove the first stop (reached) and update the direction."""
        floor = self.stops.pop(0)
        if not self.stops:
            self.direction = IDLE
        elif self.stops[0] > floor:
            self.direction = UP
        elif self.stops[0] < floor:
            self.direction = DOWN
        return floor

    def as_list(self):
        return list(self.stops)

    def direction_from(self, current_floor):
        """Direction toward the next stop from `current_floor` (IDLE if no stops)."""
        nxt = self.next_stop()
        if nxt is None:
            return IDLE
        if nxt > current_floor:
            return UP
        if nxt < current_floor:
            return DOWN
        return self.direction

    def _passes(self, current_floor, first_direction):
        """Split stops into passes: list of [direction, start, floors]."""
        passes = [[first_direction, current_floor, []]]
        position = current_floor
        for floor in self.stops:
            direction = passes[-1][0]
            if not _ahead_or_at(floor, position, direction):
                passes.append([_flip(direction), position, []])
            passes[-1][2].append(floor)
            position = floor
        return passes

    def insert_trip(self, src, dst, current_floor):
        """Add a trip's pickup and dropoff floors in LOOK order (D1)."""
        trip_direction = UP if dst > src else DOWN
        if self.direction == IDLE or not self.stops:
            if src > current_floor:
                first = UP
            elif src < current_floor:
                first = DOWN
            else:
                first = trip_direction
        else:
            first = self.direction
        passes = self._passes(current_floor, first)

        i = 0
        while True:
            if i == len(passes):
                previous = passes[-1]
                end = previous[2][-1] if previous[2] else previous[1]
                passes.append([_flip(previous[0]), end, []])
            direction, start, floors = passes[i]
            if direction == trip_direction and _ahead_or_at(src, start, direction):
                # same direction and ahead: pickup and dropoff both join this pass
                _insert_sorted(floors, src, direction)
                _insert_sorted(floors, dst, direction)
                break
            end = floors[-1] if floors else start
            if direction != trip_direction and _ahead_or_at(src, end, direction):
                # pickup at (or beyond) this pass's turning point, dropoff on the next pass
                if not floors or floors[-1] != src:
                    floors.append(src)
                if i + 1 == len(passes):
                    passes.append([trip_direction, src, []])
                _insert_sorted(passes[i + 1][2], dst, trip_direction)
                break
            i += 1

        self.stops = [floor for p in passes for floor in p[2]]
        if self.direction == IDLE and self.stops:
            self.direction = first

    def serves(self, src, dst):
        """True if the stops pick up src -> dst: src is left in the trip's direction (D1) and
        dst comes later."""
        trip_direction = UP if dst > src else DOWN
        stops = self.stops
        for index in range(len(stops) - 1):
            here, nxt = stops[index], stops[index + 1]
            if here == src and nxt != here and (UP if nxt > here else DOWN) == trip_direction:
                return dst in stops[index + 1:]
        return False

    def repair(self, trips, current_floor):
        """Re-insert any waiting trip (src, dst) the stops no longer serve.

        A pickup at a pass's turning point is lost when a later trip extends that pass, so after
        every insertion the waiting trips are checked again (found in feature 005).
        """
        for _ in range(len(trips) + 1):
            broken = [t for t in trips if not self.serves(t[0], t[1])]
            if not broken:
                return
            self.insert_trip(broken[0][0], broken[0][1], current_floor)


def _insert_sorted(floors, floor, direction):
    """Insert `floor` into one pass keeping its order; no duplicates within a pass."""
    if floor in floors:
        return
    for index, existing in enumerate(floors):
        if (direction == UP and floor < existing) or (direction == DOWN and floor > existing):
            floors.insert(index, floor)
            return
    floors.append(floor)
