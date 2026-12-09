"""WhatIfElevator: a SimElevator that can park and give a waiting passenger away (D24, R3, R4)."""
from elevator_core.rules import DOWN, UP, LookQueue
from simulator.elevator import BOARD, IDLE, SimElevator
from simulator.trip import WAITING
from whatif.queue_ops import without_trip


class WhatIfElevator(SimElevator):
    def on_doors_closed(self, event):
        events = SimElevator.on_doors_closed(self, event)
        if self.phase == IDLE:
            target = self.sink.park_target(self)
            if target is not None:
                events = self.park_to(target, event.time)
        return events

    def park_to(self, floor, now):
        """Drive to `floor` as a normal stop with no passengers (research R3): a request on the
        way is inserted by the usual LOOK rules, and the stop ends with a door cycle there."""
        self.queue = LookQueue([floor], UP if floor > self.floor else DOWN)
        self.sink.parked(self)
        events = self._depart(now)
        self.sink.state_changed(self, now)
        return events

    def heading_only_to(self, floor):
        return self.queue.as_list() == [floor]

    # --- reassignment (research R4) -------------------------------------------------------

    def can_give_away(self, trip):
        """A waiting passenger whose pickup is not this elevator's next stop and who is not
        boarding or blocked at the current stop."""
        if trip.status != WAITING or trip not in self.waiting or trip in self.blocked:
            return False
        if any(kind == BOARD and t is trip for kind, t in self.actions):
            return False
        return self.queue.next_stop() != trip.src

    def unassign(self, trip, now):
        """Give `trip` away: drop it and every stop that only it needed."""
        self.waiting.remove(trip)
        self.queue = without_trip(self.queue, trip.src, trip.dst,
                                  [(t.src, t.dst) for t in self.waiting],
                                  [t.dst for t in self.on_board])
        self.sink.state_changed(self, now)
