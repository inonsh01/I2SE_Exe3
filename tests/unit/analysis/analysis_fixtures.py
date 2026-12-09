"""Shared helpers for the analysis tests (pytest only): small runs written by hand."""
import copy
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CONFIG_PATH = REPO / "contracts" / "example.config.json"
EXAMPLE = json.loads(CONFIG_PATH.read_text())
HEADER = "request_id,time_s,src,dst,elevator_id,event,floor"

# The contract example (§12): R1 at 3.1 from 0 to 7 on E1
GOLDEN = [("R1", 3.1, 0, 7, "E1", "ASSIGN", 0),
          ("R1", 5.1, 0, 7, "E1", "PICKUP", 0),
          ("R1", 22.217, 0, 7, "E1", "DROPOFF", 7)]


def example():
    return copy.deepcopy(EXAMPLE)


def write_output(path, rows):
    """rows: (request_id, time_s, src, dst, elevator_id, event, floor); time_s float or raw str."""
    lines = [HEADER]
    for rid, t, src, dst, eid, event, floor in rows:
        lines.append("%s,%s,%s,%s,%s,%s,%s" % (
            rid, t if isinstance(t, str) else "%.3f" % t, src, dst, eid, event, floor))
    Path(path).write_text("\n".join(lines) + "\n")
    return path


def write_errors(path, entries):
    """entries: (request_id, time_s, reason)."""
    lines = ["request_id,time_s,reason"] + ["%s,%.3f,%s" % e for e in entries]
    Path(path).write_text("\n".join(lines) + "\n")
    return path


def trip(rid, src, dst, assign, pickup=None, dropoff=None, elevator="E1"):
    """Rows of one attempt; pickup/dropoff None leave the event out."""
    rows = [(rid, assign, src, dst, elevator, "ASSIGN", src)]
    if pickup is not None:
        rows.append((rid, pickup, src, dst, elevator, "PICKUP", src))
    if dropoff is not None:
        rows.append((rid, dropoff, src, dst, elevator, "DROPOFF", dst))
    return rows
