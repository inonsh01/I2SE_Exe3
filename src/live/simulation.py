"""LiveSimulation: the normal simulator, paced by a LiveClock and reporting to a LiveFeed
(013 research R1, R2, R5). Pacing changes no result: the files equal `simulate`'s."""
import time

from live import feed as states
from live.feed import Decision
from simulator.elevator import SimElevator
from simulator.records import OutputWriter
from simulator.simulation import Simulation


class _Stopped(Exception):
    pass


class LiveElevator(SimElevator):
    """Reports a snapshot after every event and every assignment."""

    def handle(self, event):
        events = SimElevator.handle(self, event)
        self.sink.snapshot(self, event.time)
        return events

    def assign(self, trip, now):
        events = SimElevator.assign(self, trip, now)
        self.sink.snapshot(self, now)
        return events


class _TeeOutput:
    def __init__(self, path, feed):
        self.writer, self.feed = OutputWriter(path), feed

    def write(self, event, trip, time_s, floor):
        self.writer.write(event, trip, time_s, floor)
        self.feed.row(event, trip, time_s, floor)

    def close(self):
        self.writer.close()


class LiveSimulation(Simulation):
    ELEVATOR = LiveElevator

    def __init__(self, config, requests, link, output_path, errors_path, clock, feed,
                 sleep=time.sleep):
        Simulation.__init__(self, config, requests, link, output_path, errors_path)
        self.clock, self.feed, self.sleep = clock, feed, sleep
        self.stopped = lambda: False  # the window sets this when it closes
        self._failure = None

    def run(self):
        self.feed.state = states.RUNNING
        try:
            result = Simulation.run(self)
        except _Stopped:
            self.feed.state = states.STOPPED
            self.feed.note = "stopped by the user"
            self.feed.end_time = self.feed.horizon
            return self.result
        last = max([self.feed.horizon] + [r["time_s"] for r in self.feed.rows[-1:]])
        self.feed.end_time = last
        if result.aborted:
            self.feed.state, self.feed.note = states.ABORTED, result.aborted
        else:
            self.feed.state = states.FINISHED
        return result

    def _open_output(self):
        for elevator in self.elevators.values():  # where everyone starts
            self.feed.snapshot(elevator, 0.0)
        return _TeeOutput(self.output_path, self.feed)

    def _before_event(self, event):
        self.feed.horizon = max(self.feed.horizon, event.time)
        if not self.clock.wait_until(event.time, sleep=self.sleep, stopped=self.stopped):
            raise _Stopped()

    def _on_request(self, trip, now):
        self.clock.hold_at(now)
        self.feed.state = states.WAITING
        self._failure = None
        answered = len(self.link.latencies_ms)
        start = time.perf_counter()
        try:
            Simulation._on_request(self, trip, now)
        finally:
            ms = (self.link.latencies_ms[-1] if len(self.link.latencies_ms) > answered
                  else (time.perf_counter() - start) * 1000.0)
            if self._failure is None:
                self.feed.decision(Decision(trip, now, trip.elevator_id, ms))
            else:
                self.feed.decision(Decision(trip, now, None, ms, self._failure))
            self.clock.release()
            if self.feed.state == states.WAITING:
                self.feed.state = states.RUNNING

    def _fail(self, trip, now, reason):
        self._failure = reason
        Simulation._fail(self, trip, now, reason)

    def snapshot(self, elevator, time_s):
        self.feed.snapshot(elevator, time_s)
