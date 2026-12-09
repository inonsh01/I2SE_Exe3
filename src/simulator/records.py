"""output.csv and errors.log writers (contract §12, D10, D18, D20)."""
import csv
from pathlib import Path

from contract_io import OutputCsvWriter

ERRORS_HEADER = ["request_id", "time_s", "reason"]


class OutputWriter:
    """Writes the contract output rows for trips (3-decimal times via contract_io)."""

    def __init__(self, path):
        self._csv = OutputCsvWriter(path)

    def write(self, event, trip, time, floor):
        self._csv.write_row(trip.request_id, time, trip.src, trip.dst, trip.elevator_id, event,
                            floor)

    def close(self):
        self._csv.close()


class ErrorLog:
    """Failed requests (D10): CSV request_id,time_s,reason, plus the counters for the abort rule."""

    def __init__(self, path):
        self._file = Path(path).open("w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file, lineterminator="\n")
        self._writer.writerow(ERRORS_HEADER)
        self.total = 0
        self.in_a_row = 0

    def success(self):
        self.in_a_row = 0

    def record(self, request_id, time, reason):
        self._writer.writerow([request_id, "%.3f" % time, reason])
        self._file.flush()
        self.total += 1
        self.in_a_row += 1

    def close(self):
        self._file.close()
