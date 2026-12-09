"""Event queue and event types of the discrete-event engine (D17, D19, research R2)."""
import heapq


class Event:
    """Something that happens at `time`. Subclasses add the fields they need."""

    elevator_id = None

    def __init__(self, time):
        self.time = time

    def __repr__(self):
        fields = ", ".join("%s=%r" % kv for kv in sorted(vars(self).items()))
        return "%s(%s)" % (type(self).__name__, fields)


class RequestArrival(Event):
    def __init__(self, time, trip):
        Event.__init__(self, time)
        self.trip = trip


class FloorPass(Event):
    def __init__(self, time, elevator_id, floor, token):
        Event.__init__(self, time)
        self.elevator_id = elevator_id
        self.floor = floor
        self.token = token


class ElevatorArrive(Event):
    def __init__(self, time, elevator_id, token):
        Event.__init__(self, time)
        self.elevator_id = elevator_id
        self.token = token


class DoorsOpen(Event):
    def __init__(self, time, elevator_id):
        Event.__init__(self, time)
        self.elevator_id = elevator_id


class PassengerDone(Event):
    def __init__(self, time, elevator_id):
        Event.__init__(self, time)
        self.elevator_id = elevator_id


class DoorsClosed(Event):
    def __init__(self, time, elevator_id):
        Event.__init__(self, time)
        self.elevator_id = elevator_id


class EventQueue:
    """Priority queue by (time, sequence): equal times run in scheduling order (D19)."""

    def __init__(self):
        self._heap = []
        self._sequence = 0

    def schedule(self, event):
        heapq.heappush(self._heap, (event.time, self._sequence, event))
        self._sequence += 1

    def pop(self):
        return heapq.heappop(self._heap)[2]

    def is_empty(self):
        return not self._heap

    def __len__(self):
        return len(self._heap)
