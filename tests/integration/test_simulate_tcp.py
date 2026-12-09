"""Simulator over real TCP: the same output as in-process, and broken servers (005 US3)."""
import json
import socket
import sys
import threading
import time
from pathlib import Path

import pytest

from elevator_core.allocation import NearestAllocator, SmartAllocator
from elevator_core.protocol import LineBuffer, decode, encode
from generator import PATTERNS, RequestGenerator
from server_fixtures import running_server
from simulator.links import InProcessAlgorithmLink, TcpAlgorithmLink, parse_address
from simulator.simulation import Simulation

REPO = Path(__file__).resolve().parents[2]
EXAMPLE = json.loads((REPO / "contracts" / "example.config.json").read_text())


def requests(duration=600, pattern="up_peak"):
    return RequestGenerator(EXAMPLE, pattern=PATTERNS[pattern], duration_s=duration).generate()


def run(tmp_path, link, reqs, name):
    out, err = tmp_path / (name + ".csv"), tmp_path / (name + ".log")
    try:
        result = Simulation(EXAMPLE, reqs, link, out, err).run()
    finally:
        link.close()
    return result, out, err


@pytest.mark.parametrize("allocator", [SmartAllocator, NearestAllocator])
def test_tcp_run_equals_in_process_run(tmp_path, allocator):
    reqs = requests()
    _, local, _ = run(tmp_path, InProcessAlgorithmLink(allocator()), reqs, "local")
    with running_server(allocator) as server:
        result, remote, _ = run(tmp_path, TcpAlgorithmLink(*server.address), reqs, "remote")
    assert result.failed == 0
    assert remote.read_bytes() == local.read_bytes()


class RawServer:
    """A misbehaving algorithm: `answer(n, request)` returns (delay_s, reply-or-None) or 'close'."""

    def __init__(self, answer):
        self.answer = answer
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.address = self.listener.getsockname()
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self):
        conn, _ = self.listener.accept()
        buffer, n = LineBuffer(), 0
        with conn:
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    return
                for line in buffer.feed(chunk):
                    msg = decode(line)
                    if "src" not in msg:
                        continue
                    n += 1
                    action = self.answer(n, msg)
                    if action == "close":
                        return
                    delay, reply = action
                    if reply is not None:
                        threading.Timer(delay, self._send, (conn, reply)).start()

    @staticmethod
    def _send(conn, reply):
        try:
            conn.sendall(encode(reply))
        except OSError:
            pass

    def close(self):
        self.listener.close()


def ok(request, elevator="E1"):
    return {"request_id": request["request_id"], "elevator_id": elevator}


def simple(n, gap=20.0):
    return [{"request_id": "R%d" % i, "time_s": i * gap, "src": 0, "dst": 3} for i in range(1, n + 1)]


def test_late_replies_are_timeouts_and_never_reused(tmp_path):
    server = RawServer(lambda n, r: (0.5, ok(r)) if n % 3 == 0 else (0.0, ok(r)))
    result, out, err = run(tmp_path, TcpAlgorithmLink(*server.address, timeout_s=0.2),
                           simple(9), "late")
    server.close()
    failed = [line.split(",")[0] for line in err.read_text().splitlines()[1:]]
    assert failed == ["R3", "R6", "R9"]
    assert all("timeout" in line for line in err.read_text().splitlines()[1:])
    assigned = [line.split(",")[0] for line in out.read_text().splitlines() if ",ASSIGN," in line]
    assert assigned == ["R1", "R2", "R4", "R5", "R7", "R8"]


def test_wrong_elevator_aborts_after_ten(tmp_path):
    server = RawServer(lambda n, r: (0.0, ok(r, "E9")))
    result, out, err = run(tmp_path, TcpAlgorithmLink(*server.address), simple(30), "wrong")
    server.close()
    assert "10 consecutive" in result.aborted and result.requests == 10


def test_disconnecting_server_fails_fast_and_aborts(tmp_path):
    server = RawServer(lambda n, r: "close" if n == 6 else (0.0, ok(r)))
    start = time.perf_counter()
    result, out, err = run(tmp_path, TcpAlgorithmLink(*server.address), simple(30), "gone")
    server.close()
    assert "10 consecutive" in result.aborted
    assert result.requests == 15 and time.perf_counter() - start < 3.0


def test_connecting_to_a_closed_port_raises():
    holder = socket.socket()
    holder.bind(("127.0.0.1", 0))
    port = holder.getsockname()[1]
    holder.close()
    with pytest.raises(OSError):
        TcpAlgorithmLink("127.0.0.1", port)


def test_parse_address():
    assert parse_address("localhost:5000") == ("localhost", 5000)
    assert parse_address("192.168.4.1:5000") == ("192.168.4.1", 5000)
    for bad in ("nope", "host:", ":5000", "host:abc", "host:70000"):
        with pytest.raises(ValueError):
            parse_address(bad)


def test_one_hour_of_up_peak_over_tcp_is_fast_and_complete(tmp_path):
    reqs = requests(duration=3600)
    with running_server(SmartAllocator) as server:
        start = time.perf_counter()
        result, out, _ = run(tmp_path, TcpAlgorithmLink(*server.address), reqs, "hour")
        elapsed = time.perf_counter() - start
    assert result.failed == 0 and result.aborted is None
    completed = {line.split(",")[0].split("-")[0]
                 for line in out.read_text().splitlines() if ",DROPOFF," in line}
    assert completed == {r["request_id"] for r in reqs}
    print("one hour: %d requests, %d retries, %.1f s" % (len(reqs), result.retries, elapsed))
    assert elapsed < 15.0, elapsed  # SC-004
