"""Simulation: the discrete-event run loop (D17, D10, research R7-R9)."""
import random
import time

from contract_io import ContractError, validate_response
from elevator_core.rules import ElevatorSpec
from simulator.elevator import SimElevator
from simulator.events import EventQueue, RequestArrival
from simulator.records import ErrorLog, OutputWriter
from simulator.trip import FAILED, Trip

ABORT_IN_A_ROW = 10        # D10, constants in code (P4)
ABORT_MIN_REQUESTS = 20
ABORT_FAILED_SHARE = 0.5


class SimulationResult:
    def __init__(self):
        self.requests = 0
        self.retries = 0
        self.failed = 0
        self.latencies_ms = []
        self.aborted = None
        self.wall_s = 0.0

    def summary_lines(self):
        lines = ["simulated %d requests (%d retries), %d failed, in %.1f s"
                 % (self.requests, self.retries, self.failed, self.wall_s)]
        if self.latencies_ms:
            ms = self.latencies_ms
            lines.append("algorithm response time: min %.1f ms, avg %.1f ms, max %.1f ms"
                         % (min(ms), sum(ms) / len(ms), max(ms)))
        else:
            lines.append("algorithm response time: no answered requests")
        if self.aborted:
            lines.append("run aborted: " + self.aborted)
        return lines


class Simulation:
    """Run requests through the elevators, asking `link` for every assignment."""

    ELEVATOR = SimElevator  # the what-if experiments (D24) use a subclass

    def __init__(self, config, requests, link, output_path, errors_path):
        self.config = config
        self.requests = requests
        self.link = link
        self.output_path = output_path
        self.errors_path = errors_path
        self.events = EventQueue()
        self.result = SimulationResult()
        self.elevators = {}
        self.output = None
        self.errors = None

    def run(self):
        started = time.perf_counter()
        rng = random.Random(self.config["seed"])
        for e in self.config["building"]["elevators"]:
            self.elevators[e["id"]] = self.ELEVATOR(ElevatorSpec.from_dict(e), rng, self)
        self.output = self._open_output()
        self.errors = ErrorLog(self.errors_path)
        try:
            self.link.send_config(self.config)
            for request in self.requests:
                trip = Trip.from_request(request)
                self.events.schedule(RequestArrival(trip.request_time, trip))
            while not self.events.is_empty() and self.result.aborted is None:
                event = self.events.pop()
                self._before_event(event)
                if isinstance(event, RequestArrival):
                    self._on_request(event.trip, event.time)
                else:
                    for new in self.elevators[event.elevator_id].handle(event):
                        self.events.schedule(new)
        finally:
            self.output.close()
            self.errors.close()
        self.result.latencies_ms = list(self.link.latencies_ms)
        self.result.wall_s = time.perf_counter() - started
        return self.result

    def _open_output(self):
        return OutputWriter(self.output_path)

    def _before_event(self, event):
        """Called before each event is handled; the live view (013) paces the run here."""

    # --- requests (D9, D10) ---------------------------------------------------------------

    def _on_request(self, trip, now):
        for elevator in self.elevators.values():
            self.link.send_state(elevator.to_state(now))
        self.result.requests += 1
        request = trip.as_request()
        reply = self.link.request(request)
        if reply is None:
            self._fail(trip, now, self.link.last_error or "no response")
            return
        try:
            validate_response(reply, request, self.config)
        except ContractError as e:
            self._fail(trip, now, "invalid response: " + str(e))
            return
        self.errors.success()
        elevator = self.elevators[reply["elevator_id"]]
        trip.elevator_id = elevator.id
        self.output.write("ASSIGN", trip, now, trip.src)
        for new in elevator.assign(trip, now):
            self.events.schedule(new)

    def _fail(self, trip, now, reason):
        trip.status = FAILED
        self.result.failed += 1
        self.errors.record(trip.request_id, now, reason)
        if self.errors.in_a_row >= ABORT_IN_A_ROW:
            self.result.aborted = "%d consecutive failed requests" % ABORT_IN_A_ROW
        elif (self.result.requests >= ABORT_MIN_REQUESTS
              and self.errors.total > ABORT_FAILED_SHARE * self.result.requests):
            self.result.aborted = "more than 50%% of requests failed (%d of %d)" % (
                self.errors.total, self.result.requests)

    # --- sink for SimElevator (research R3) -----------------------------------------------

    def row(self, event, trip, time_s, floor):
        self.output.write(event, trip, time_s, floor)

    def retry(self, trip, time_s):
        self.result.retries += 1
        self.events.schedule(RequestArrival(time_s, trip.make_retry(time_s)))

    def state_changed(self, elevator, time_s):
        self.link.send_state(elevator.to_state(time_s))
