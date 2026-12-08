"""Read and write the contract CSV files: requests.csv (§11) and output.csv (§12).

Design: decision D18 (times with 3 decimals); research.md R4.
"""
import csv
from pathlib import Path

from contract_io.errors import ContractError
from elevator_core.rules import floors_from_contract

REQUESTS_HEADER = ["request_id", "time_s", "src", "dst"]
OUTPUT_HEADER = ["request_id", "time_s", "src", "dst", "elevator_id", "event", "floor"]
EVENTS = ("ASSIGN", "PICKUP", "DROPOFF")


def _format_time(t):
    return f"{t:.3f}"


def _read_rows(path, header):
    """Yield (line_number, row dict) after checking the exact header. Header is line 1."""
    path = Path(path)
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        first = next(reader, None)
        if first != header:
            raise ContractError(
                f"{path.name}: header must be '{','.join(header)}', got "
                f"'{','.join(first or [])}'"
            )
        for line_number, values in enumerate(reader, start=2):
            if not values:
                continue
            if len(values) != len(header):
                raise ContractError(
                    f"{path.name} row {line_number}: expected {len(header)} columns, got {len(values)}"
                )
            yield line_number, dict(zip(header, values))


def _parse(path, line_number, row, column, kind):
    try:
        value = kind(row[column])
    except ValueError:
        raise ContractError(
            f"{Path(path).name} row {line_number} ({row['request_id']}): {column} '{row[column]}' "
            f"is not {'an integer' if kind is int else 'a number'}"
        ) from None
    if column == "time_s" and value < 0:
        raise ContractError(
            f"{Path(path).name} row {line_number} ({row['request_id']}): time_s must be >= 0"
        )
    return value


def _request_from_row(path, line_number, row):
    if not row["request_id"]:
        raise ContractError(f"{Path(path).name} row {line_number}: empty request_id")
    return {
        "request_id": row["request_id"],
        "time_s": _parse(path, line_number, row, "time_s", float),
        "src": _parse(path, line_number, row, "src", int),
        "dst": _parse(path, line_number, row, "dst", int),
    }


def check_request(request, config):
    """Contract §13 rule 6. Returns an error reason, or None if the request is valid."""
    src, dst = request["src"], request["dst"]
    if src == dst:
        return f"src and dst are both floor {src} (contract §13 rule 6)"
    for elevator in config["building"]["elevators"]:
        floors = floors_from_contract(elevator["floors"])
        if src in floors and dst in floors:
            return None
    return f"no elevator serves both floor {src} and floor {dst} (contract §13 rule 6)"


def read_requests(path, config):
    """Read requests.csv: exact header, sorted by (time_s, request_id), unique ids, rule 6."""
    name = Path(path).name
    requests = []
    seen = set()
    previous = None
    for line_number, row in _read_rows(path, REQUESTS_HEADER):
        request = _request_from_row(path, line_number, row)
        where = f"{name} row {line_number} ({request['request_id']})"
        if request["request_id"] in seen:
            raise ContractError(f"{where}: duplicate request_id")
        seen.add(request["request_id"])
        if previous is not None:
            if request["time_s"] < previous["time_s"]:
                raise ContractError(
                    f"{where}: time {_format_time(request['time_s'])} is earlier than previous "
                    f"row ({_format_time(previous['time_s'])})"
                )
            if request["time_s"] == previous["time_s"] and request["request_id"] < previous["request_id"]:
                raise ContractError(
                    f"{where}: at equal time, {request['request_id']} must come before "
                    f"{previous['request_id']}"
                )
        reason = check_request(request, config)
        if reason:
            raise ContractError(f"{where}: {reason}")
        requests.append(request)
        previous = request
    return requests


def write_requests(path, requests):
    """Write requests.csv sorted by (time_s, request_id), times with 3 decimals."""
    ordered = sorted(requests, key=lambda r: (r["time_s"], r["request_id"]))
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(REQUESTS_HEADER)
        for r in ordered:
            writer.writerow([r["request_id"], _format_time(r["time_s"]), r["src"], r["dst"]])


class OutputCsvWriter:
    """Write output.csv rows (one per request per event). Usable as a context manager."""

    def __init__(self, path):
        self._file = Path(path).open("w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file, lineterminator="\n")
        self._writer.writerow(OUTPUT_HEADER)

    def write_row(self, request_id, time_s, src, dst, elevator_id, event, floor):
        if event not in EVENTS:
            raise ContractError(f"output row {request_id}: unknown event '{event}'")
        self._writer.writerow(
            [request_id, _format_time(time_s), src, dst, elevator_id, event, floor]
        )

    def close(self):
        self._file.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def read_output(path):
    """Read output.csv: exact header, typed values, event in EVENTS."""
    name = Path(path).name
    rows = []
    for line_number, row in _read_rows(path, OUTPUT_HEADER):
        if row["event"] not in EVENTS:
            raise ContractError(
                f"{name} row {line_number} ({row['request_id']}): unknown event '{row['event']}'"
            )
        rows.append(
            {
                "request_id": row["request_id"],
                "time_s": _parse(path, line_number, row, "time_s", float),
                "src": _parse(path, line_number, row, "src", int),
                "dst": _parse(path, line_number, row, "dst", int),
                "elevator_id": row["elevator_id"],
                "event": row["event"],
                "floor": _parse(path, line_number, row, "floor", int),
            }
        )
    return rows
