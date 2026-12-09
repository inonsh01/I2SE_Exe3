"""Shared helpers for the GUI tests (pytest only)."""
import copy
import json
import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")   # frames are drawn off-screen in tests
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

REPO = Path(__file__).resolve().parents[3]
CONFIG_PATH = REPO / "contracts" / "example.config.json"
EXAMPLE = json.loads(CONFIG_PATH.read_text())
HEADER = "request_id,time_s,src,dst,elevator_id,event,floor"


def example():
    return copy.deepcopy(EXAMPLE)


def row(rid, t, src, dst, eid, event, floor):
    return {"request_id": rid, "time_s": t, "src": src, "dst": dst, "elevator_id": eid,
            "event": event, "floor": floor}


def trip(rid, src, dst, assign, pickup=None, dropoff=None, elevator="E1"):
    rows = [row(rid, assign, src, dst, elevator, "ASSIGN", src)]
    if pickup is not None:
        rows.append(row(rid, pickup, src, dst, elevator, "PICKUP", src))
    if dropoff is not None:
        rows.append(row(rid, dropoff, src, dst, elevator, "DROPOFF", dst))
    return rows


GOLDEN = trip("R1", 0, 7, 3.1, 5.1, 22.217)


def write_output(path, rows):
    lines = [HEADER] + ["%s,%.3f,%d,%d,%s,%s,%d" % (r["request_id"], r["time_s"], r["src"],
                                                     r["dst"], r["elevator_id"], r["event"],
                                                     r["floor"])
                        for r in sorted(rows, key=lambda r: r["time_s"])]
    Path(path).write_text("\n".join(lines) + "\n")
    return path
