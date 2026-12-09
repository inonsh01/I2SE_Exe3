"""Load a run and link attempts into passenger journeys (D4, D21, research R1)."""
import csv
from pathlib import Path

from contract_io import ContractError, load_config, read_output

ERRORS_HEADER = ["request_id", "time_s", "reason"]


def passenger_of(request_id, known_ids):
    """(passenger_id, attempt number): 'R5-2' is attempt 2 of 'R5' when 'R5' is in the run."""
    base, sep, number = request_id.rpartition("-")
    if sep and number.isdigit() and int(number) >= 2 and base in known_ids:
        return base, int(number)
    return request_id, 1


def read_errors(path):
    """errors.log (D20) -> list of (request_id, time_s, reason)."""
    path = Path(path)
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header != ERRORS_HEADER:
            raise ContractError("%s: header must be '%s'" % (path.name, ",".join(ERRORS_HEADER)))
        entries = []
        for line_number, row in enumerate(reader, start=2):
            if len(row) != 3:
                raise ContractError("%s line %d: expected 3 fields" % (path.name, line_number))
            try:
                entries.append((row[0], float(row[1]), row[2]))
            except ValueError:
                raise ContractError("%s line %d: time_s is not a number" % (path.name, line_number))
    return entries


class Attempt:
    """One request ID of a passenger: its rows by event, and whether it failed (errors.log)."""

    def __init__(self, request_id, number):
        self.request_id = request_id
        self.number = number
        self.events = {}
        self.failed = False

    def time(self, event):
        row = self.events.get(event)
        return row["time_s"] if row else None


class Journey:
    """One passenger: attempts R5, R5-2, … in order (D4)."""

    def __init__(self, passenger_id):
        self.passenger_id = passenger_id
        self.attempts = []
        self.src = self.dst = None

    @property
    def last(self):
        return self.attempts[-1]

    @property
    def delivered(self):
        return "DROPOFF" in self.last.events

    @property
    def assign_time(self):
        return self.attempts[0].time("ASSIGN")

    @property
    def pickup_time(self):
        return self.last.time("PICKUP")

    @property
    def dropoff_time(self):
        return self.last.time("DROPOFF")

    def _first_time(self, error_times):
        if self.assign_time is not None:
            return self.assign_time
        return error_times.get(self.attempts[0].request_id, 0.0)

    # D21: times are defined only for delivered passengers
    @property
    def total(self):
        return self.dropoff_time - self.assign_time if self.delivered else None

    @property
    def waiting(self):
        return self.pickup_time - self.assign_time if self.delivered else None

    @property
    def travel(self):
        return self.dropoff_time - self.pickup_time if self.delivered else None


def link(rows, errors=None, extra_ids=()):
    """Group rows (and failed IDs) into journeys, ordered by first time, then passenger ID."""
    errors = errors or []
    ids = {r["request_id"] for r in rows} | {e[0] for e in errors} | set(extra_ids)
    attempts = {}
    journeys = {}

    def attempt(request_id):
        if request_id not in attempts:
            pid, number = passenger_of(request_id, ids)
            journey = journeys.setdefault(pid, Journey(pid))
            attempts[request_id] = Attempt(request_id, number)
            journey.attempts.append(attempts[request_id])
        return attempts[request_id]

    for row in rows:
        a = attempt(row["request_id"])
        a.events.setdefault(row["event"], row)
        journey = journeys[passenger_of(row["request_id"], ids)[0]]
        if journey.src is None:
            journey.src, journey.dst = row["src"], row["dst"]
    for request_id, _, _ in errors:
        attempt(request_id).failed = True
    for journey in journeys.values():
        journey.attempts.sort(key=lambda a: a.number)
    error_times = {e[0]: e[1] for e in errors}
    return sorted(journeys.values(), key=lambda j: (j._first_time(error_times), j.passenger_id))


class RunData:
    """A finished run: config, output rows, failed requests (None without a log), journeys."""

    def __init__(self, config, rows, errors=None, name="run"):
        self.config = config
        self.rows = rows
        self.errors = errors
        self.name = name
        self.journeys = link(rows, errors)

    @classmethod
    def load(cls, config_path, output_path, errors_path=None):
        config = load_config(config_path)
        rows = read_output(output_path)
        errors = read_errors(errors_path) if errors_path else None
        return cls(config, rows, errors, Path(output_path).stem)
