"""LiveFeed: what a running simulation reports, read by the window (013 research R1, R3).

Append-only lists, written by the simulation thread and read by the window thread.
"""
import bisect

CONNECTING, RUNNING, WAITING, PAUSED, FINISHED, STOPPED, ABORTED = (
    "connecting", "running", "waiting for the board", "paused", "finished", "stopped", "aborted")


class Snapshot:
    """One elevator right after an event: enough to draw it at any later time."""

    __slots__ = ("time", "phase", "floor", "trip_from", "trip_start", "target", "onboard",
                 "waiting")

    def __init__(self, time, elevator):
        self.time = time
        self.phase = elevator.phase
        self.floor = elevator.floor
        self.trip_from, self.trip_start, self.target = (elevator.trip_from, elevator.trip_start,
                                                        elevator.target)
        # as the contract rows count it: riding from PICKUP (doors open) to DROPOFF, so the
        # passengers still boarding ride already and those still leaving do not
        boarding = [t for kind, t in elevator.actions if kind == "board"]
        leaving = sum(1 for kind, _ in elevator.actions if kind == "exit")
        self.onboard = len(elevator.on_board) - leaving + len(boarding)
        waiting = {}
        for trip in elevator.waiting:
            if trip.status == "waiting" and trip not in boarding:
                waiting[trip.src] = waiting.get(trip.src, 0) + 1
        self.waiting = waiting


class Decision:
    """One request to the algorithm: the chosen elevator, or None and the reason."""

    __slots__ = ("request_id", "time_s", "src", "dst", "elevator_id", "ms", "reason")

    def __init__(self, trip, time_s, elevator_id, ms, reason=None):
        self.request_id, self.time_s, self.src, self.dst = trip.request_id, time_s, trip.src, trip.dst
        self.elevator_id, self.ms, self.reason = elevator_id, ms, reason


class LiveFeed:
    def __init__(self, config, requests):
        self.config = config
        self.total_requests = len(requests)
        self.last_request_s = max((r["time_s"] for r in requests), default=0.0)
        self.snapshots = {e["id"]: [] for e in config["building"]["elevators"]}
        self._snapshot_times = {e["id"]: [] for e in config["building"]["elevators"]}
        self.rows = []
        self.decisions = []
        self._decision_times = []
        self.state = CONNECTING
        self.horizon = 0.0  # the simulation has handled everything before this time
        self.end_time = None  # set when the run is over
        self.note = ""  # why it stopped, if it did
        self._first_assign = {}
        self._dropoffs = []
        self._pickups, self._wait_sums = [], [0.0]

    # --- written by the simulation ----------------------------------------------------------
    def snapshot(self, elevator, time):
        self.snapshots[elevator.id].append(Snapshot(time, elevator))
        self._snapshot_times[elevator.id].append(time)

    def row(self, event, trip, time, floor):
        self.rows.append({"request_id": trip.request_id, "time_s": time, "src": trip.src,
                          "dst": trip.dst, "elevator_id": trip.elevator_id, "event": event,
                          "floor": floor})
        if event == "ASSIGN":
            self._first_assign.setdefault(trip.original_id, time)
        elif event == "PICKUP":
            self._pickups.append(time)
            self._wait_sums.append(self._wait_sums[-1] + time - self._first_assign[trip.original_id])
        elif event == "DROPOFF":
            self._dropoffs.append(time)

    def decision(self, decision):
        self.decisions.append(decision)
        self._decision_times.append(decision.time_s)

    # --- read by the window -----------------------------------------------------------------
    def latest(self, elevator_id, t):
        """The elevator's last snapshot at or before t, or None."""
        i = bisect.bisect_right(self._snapshot_times[elevator_id], t) - 1
        return self.snapshots[elevator_id][i] if i >= 0 else None

    def decisions_by(self, t):
        """The decisions made at or before t, in order."""
        return self.decisions[:bisect.bisect_right(self._decision_times, t)]

    def delivered_by(self, t):
        return bisect.bisect_right(self._dropoffs, t)

    def average_wait_by(self, t):
        n = bisect.bisect_right(self._pickups, t)
        return self._wait_sums[n] / n if n else None
