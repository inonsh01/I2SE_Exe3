"""Run one shared vector through an allocator (MicroPython and CPython).

A vector is contract messages in -> expected Responses out (T3,
specs/002-allocation-core/contracts/vector-format.md).
"""
import json

from elevator_core.allocation import ALGORITHMS
from elevator_core.protocol import AlgorithmSession, encode


def load_vector(path):
    with open(path) as f:
        return json.load(f)


def run_vector(vector):
    """Return a list of mismatch descriptions (empty when the vector passes)."""
    errors = []
    allocator = ALGORITHMS[vector["algorithm"]](**vector.get("params", {}))
    session = AlgorithmSession(allocator, on_error=errors.append)
    replies = []
    for msg in vector["messages"]:
        reply = session.handle_line(encode(msg))
        if reply is not None:
            replies.append(reply)

    mismatches = []
    expected = vector["expected"]
    for index, want in enumerate(expected):
        got = replies[index] if index < len(replies) else None
        if got != want:
            got_text = got["elevator_id"] if got else "no reply"
            mismatches.append("request %s expected %s got %s"
                              % (want["request_id"], want["elevator_id"], got_text))
    if len(replies) > len(expected):
        mismatches.append("%d replies, expected %d" % (len(replies), len(expected)))
    for error in errors:
        mismatches.append("error: " + error)
    return mismatches
