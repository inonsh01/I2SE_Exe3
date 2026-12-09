"""WhatIfSimulation: the normal simulator plus parking and reassignment (D24, research R3-R6).

In-process only. The output is still a valid contract output.csv: rows are buffered, and each
ASSIGN row names the elevator that finally served that attempt, at its original time.
"""
from contract_io import OutputCsvWriter
from generator.patterns import lobby_floor
from simulator.elevator import IDLE
from simulator.links import InProcessAlgorithmLink
from simulator.simulation import Simulation, SimulationResult
from whatif.elevator import WhatIfElevator

RECONSIDER = 10  # passengers reconsidered per request, longest-waiting first (research R5)
MOVE_MARGIN_S = 5.0  # a move must save more than this


class WhatIfResult(SimulationResult):
    def __init__(self):
        SimulationResult.__init__(self)
        self.moves = 0
        self.parking_trips = 0


class BufferedOutput:
    def __init__(self, path):
        self.path = path
        self.rows = []

    def write(self, event, trip, time, floor):
        self.rows.append((event, trip, time, floor, trip.elevator_id))

    def close(self):
        writer = OutputCsvWriter(self.path)
        try:
            for event, trip, time, floor, elevator_id in self.rows:
                if event == "ASSIGN":
                    elevator_id = trip.elevator_id  # the elevator that finally took this attempt
                writer.write_row(trip.request_id, time, trip.src, trip.dst, elevator_id, event,
                                 floor)
        finally:
            writer.close()


class WhatIfSimulation(Simulation):
    ELEVATOR = WhatIfElevator

    def __init__(self, config, requests, allocator, output_path, errors_path, park=False,
                 reassign=False, reconsider=RECONSIDER, move_margin_s=MOVE_MARGIN_S):
        Simulation.__init__(self, config, requests, InProcessAlgorithmLink(allocator),
                            output_path, errors_path)
        self.allocator = allocator
        self.park = park
        self.reassign = reassign
        self.reconsider = reconsider
        self.move_margin_s = move_margin_s
        self.lobby = lobby_floor(config)
        self.result = WhatIfResult()
        if reassign and not hasattr(allocator, "reconsider"):
            raise ValueError("reassignment needs an allocator with reconsider() (ReassigningSmart)")

    def _on_request(self, trip, now):
        Simulation._on_request(self, trip, now)
        if self.reassign and self.result.aborted is None:
            self._reassign(now)

    # --- reassignment (research R5) -------------------------------------------------------

    def _reassign(self, now):
        """Reconsider the longest-waiting passengers that can still be moved and that another
        elevator serves (a passenger only one elevator serves has nowhere to go)."""
        movable = [(t, e) for e in self.elevators.values() for t in e.waiting
                   if e.can_give_away(t) and self._has_alternative(t, e)]
        movable.sort(key=lambda pair: (pair[0].request_time, pair[0].request_id))
        for trip, old in movable[:self.reconsider]:
            if not old.can_give_away(trip):
                continue  # an earlier move this round changed its elevator's stops
            new_id = self.allocator.reconsider(trip.request_id, now, self.move_margin_s)
            if new_id is None or new_id == old.id:
                continue
            old.unassign(trip, now)
            for event in self.elevators[new_id].assign(trip, now):
                self.events.schedule(event)
            self.result.moves += 1

    def _has_alternative(self, trip, current):
        return any(other is not current and other.spec.serves(trip.src)
                   and other.spec.serves(trip.dst) for other in self.elevators.values())

    def _open_output(self):
        return BufferedOutput(self.output_path)

    # --- parking (research R3) ------------------------------------------------------------

    def park_target(self, elevator):
        """The lobby, if `elevator` serves it, is not there, and no other elevator waits there
        or is heading only there."""
        if not self.park or not elevator.spec.serves(self.lobby) or elevator.floor == self.lobby:
            return None
        for other in self.elevators.values():
            if other is elevator:
                continue
            if (other.phase == IDLE and other.floor == self.lobby) or other.heading_only_to(self.lobby):
                return None
        return self.lobby

    def parked(self, elevator):
        self.result.parking_trips += 1
