"""Closed-form helpers on top of the shared motion model (D8, research R4)."""
import math

_TOLERANCE = 1e-9


def time_to_cover(motion, distance, x):
    """Seconds after departure at which a rest-to-rest trip of `distance` floors has covered x."""
    d = abs(distance)
    x = min(max(x, 0.0), d)
    if x <= 0:
        return 0.0
    a, v = motion.a, motion.v
    total = motion.travel_time(d)
    if d >= motion.full_speed_distance:
        t1 = v / a
        x1 = 0.5 * a * t1 * t1
        if x <= x1:
            return math.sqrt(2 * x / a)
        if x <= d - x1:
            return t1 + (x - x1) / v
    elif x <= d / 2:
        return math.sqrt(2 * x / a)
    return total - math.sqrt(max(2 * (d - x) / a, 0.0))


def first_stoppable_floor(motion, from_floor, to_floor, elapsed):
    """The first whole floor ahead where the elevator can still stop, never beyond to_floor.

    The floor it departed from never counts: that stop is finished.
    """
    position = motion.position_at(from_floor, to_floor, elapsed)
    braking = motion.braking_distance(motion.speed_at(from_floor, to_floor, elapsed))
    if to_floor > from_floor:
        floor = max(math.ceil(position + braking - _TOLERANCE), from_floor + 1)
        return min(floor, to_floor)
    floor = min(math.floor(position - braking + _TOLERANCE), from_floor - 1)
    return max(floor, to_floor)
