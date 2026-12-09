"""Firmware server loop with fake sockets (008 research R1, FR-002..FR-007).

MicroPython-compatible style: plain functions and asserts, so tests/mpy_runner.py runs the same
tests on the MicroPython Unix port.
"""
import sys

_FW = "firmware/esp32"
try:  # CPython: find the folder from this file; the MicroPython runner runs from the repo root
    import os
    _FW = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))), "firmware", "esp32")
except (ImportError, AttributeError, NameError):
    pass
if _FW not in sys.path:
    sys.path.insert(0, _FW)

import server  # noqa: E402
from elevator_core.allocation import Allocator  # noqa: E402
from elevator_core.protocol import decode, encode  # noqa: E402

CONFIG = {"seed": 1, "building": {"name": "B", "floors": {"min": 0, "max": 9}, "elevators": []}}
STATE = {"elevator_id": "E1", "time_s": 1.0, "floor": 0, "queue": []}


def request(n):
    return {"request_id": "R%d" % n, "time_s": float(n), "src": 0, "dst": 5}


class Always(Allocator):
    """Answers every request with one elevator and remembers what it saw."""

    def __init__(self, elevator_id="E1"):
        self.elevator_id = elevator_id
        self.configs = 0
        self.states = 0

    def on_config(self, config):
        self.configs += 1

    def on_state(self, state):
        self.states += 1

    def on_request(self, request):
        return self.elevator_id


class Stop(Exception):
    """Ends serve_forever in a test: raised by the fake listener when no connection is left."""


class FakeConn:
    def __init__(self, chunks, send_error=None):
        self.chunks = list(chunks)
        self.sent = []
        self.closed = False
        self.send_error = send_error

    def recv(self, size):
        if not self.chunks:
            return b""
        chunk = self.chunks.pop(0)
        if isinstance(chunk, Exception):
            raise chunk
        return chunk

    def sendall(self, data):
        if self.send_error is not None:
            raise self.send_error
        self.sent.append(data)

    def setsockopt(self, *args):
        pass

    def close(self):
        self.closed = True

    def replies(self):
        return [decode(line) for line in b"".join(self.sent).split(b"\n") if line]


class FakeListener:
    def __init__(self, conns):
        self.conns = list(conns)

    def accept(self):
        if not self.conns:
            raise Stop()
        return self.conns.pop(0), ("192.168.4.2", 50000 + len(self.conns))


class FakeLed:
    def __init__(self):
        self.history = []

    def connected(self, on):
        self.history.append(on)


def lines(*messages):
    return b"".join(encode(m) for m in messages)


# --- one connection -------------------------------------------------------------------------

def test_answers_each_request_in_order():
    conn = FakeConn([lines(CONFIG, STATE, request(1), STATE, request(2))])
    log = []
    counts = server.serve_connection(conn, Always(), log.append)
    assert counts == (2, 2)
    assert conn.replies() == [{"request_id": "R1", "elevator_id": "E1"},
                              {"request_id": "R2", "elevator_id": "E1"}]
    assert conn.closed


def test_lines_split_across_packets_are_joined():
    data = lines(CONFIG, request(1))
    conn = FakeConn([data[:7], data[7:30], data[30:]])
    assert server.serve_connection(conn, Always(), [].append) == (1, 1)
    assert conn.replies() == [{"request_id": "R1", "elevator_id": "E1"}]


def test_bad_line_is_skipped_and_logged():
    conn = FakeConn([b"not json\n" + lines(CONFIG, request(1))])
    log = []
    assert server.serve_connection(conn, Always(), log.append) == (1, 1)
    assert len([line for line in log if line.startswith("protocol error: ")]) == 1


def test_receive_error_ends_only_the_connection():
    conn = FakeConn([lines(CONFIG, request(1)), OSError(104)])
    log = []
    assert server.serve_connection(conn, Always(), log.append) == (1, 1)
    assert conn.closed
    assert any(line.startswith("connection lost") for line in log)


def test_send_error_ends_only_the_connection():
    conn = FakeConn([lines(CONFIG, request(1)), lines(request(2))], send_error=OSError(32))
    log = []
    assert server.serve_connection(conn, Always(), log.append) == (1, 0)
    assert conn.closed
    assert any(line.startswith("connection lost") for line in log)


def test_unfinished_line_at_close_is_reported():
    conn = FakeConn([lines(CONFIG) + b'{"request_id": "R1"'])
    log = []
    server.serve_connection(conn, Always(), log.append)
    assert any("unfinished line" in line for line in log)


def test_free_memory_is_reported_every_mem_every_requests():
    msgs = [CONFIG]
    for n in range(1, 8):
        msgs.extend([STATE, request(n)])
    conn = FakeConn([lines(*msgs)])
    log = []
    server.serve_connection(conn, Always(), log.append, mem_free=lambda: 1234, gc_every=2,
                            mem_every=3)
    assert [line for line in log if line.startswith("mem free")] == [
        "mem free 1234 after 3 requests", "mem free 1234 after 6 requests"]


def test_no_memory_line_without_mem_free():
    conn = FakeConn([lines(CONFIG, request(1), request(2))])
    log = []
    server.serve_connection(conn, Always(), log.append, mem_free=None, mem_every=1)
    assert not [line for line in log if line.startswith("mem free")]


# --- serve_forever ------------------------------------------------------------------------

def test_each_connection_gets_a_fresh_allocator():
    made = []

    def factory():
        made.append(Always("E%d" % (len(made) + 1)))
        return made[-1]

    first = FakeConn([lines(CONFIG, request(1))])
    second = FakeConn([lines(CONFIG, request(1))])
    try:
        server.serve_forever(FakeListener([first, second]), factory, [].append)
    except Stop:
        pass
    assert len(made) == 2 and made[0].configs == 1 and made[1].configs == 1
    assert first.replies()[0]["elevator_id"] == "E1"
    assert second.replies()[0]["elevator_id"] == "E2"


def test_led_on_while_connected_and_blinking_between():
    led = FakeLed()
    conns = [FakeConn([lines(CONFIG, request(1))]), FakeConn([])]
    try:
        server.serve_forever(FakeListener(conns), Always, [].append, led=led)
    except Stop:
        pass
    assert led.history == [False, True, False, True, False]


def test_connection_lines_are_logged():
    log = []
    try:
        server.serve_forever(FakeListener([FakeConn([lines(CONFIG, request(1))])]), Always,
                             log.append)
    except Stop:
        pass
    assert log[0] == "connection from 192.168.4.2:50000"
    assert log[-1] == "connection from 192.168.4.2:50000 closed: 1 requests, 1 answered"


def test_a_crash_in_one_connection_does_not_stop_the_server():
    made = []

    def factory():  # the first allocator cannot even be built (e.g. out of memory)
        made.append(1)
        if len(made) == 1:
            raise MemoryError("full")
        return Always()

    first, second = FakeConn([lines(CONFIG)]), FakeConn([lines(CONFIG, request(1))])
    log = []
    try:
        server.serve_forever(FakeListener([first, second]), factory, log.append)
    except Stop:
        pass
    assert first.closed
    assert second.replies() == [{"request_id": "R1", "elevator_id": "E1"}]
    assert any(line.startswith("connection failed: MemoryError") for line in log)


def test_peer_text_handles_tuples_and_raw_addresses():
    assert server.peer_text(("192.168.4.2", 5000)) == "192.168.4.2:5000"
    assert server.peer_text(b"\x10\x02\x13\x88\x7f\x00\x00\x01" + bytes(8)) == "127.0.0.1:5000"
    assert server.peer_text(None) == "?"


class OldConn(FakeConn):
    """A socket without sendall (MicroPython before 1.27) that sends at most 10 bytes a call."""

    def __getattribute__(self, name):
        if name == "sendall":
            raise AttributeError(name)
        return object.__getattribute__(self, name)

    def send(self, data):
        piece = bytes(data[:10])
        self.sent.append(piece)
        return len(piece)


def test_works_without_sendall_and_with_partial_sends():
    conn = OldConn([lines(CONFIG, request(1), request(2))])
    assert server.serve_connection(conn, Always(), [].append) == (2, 2)
    assert conn.replies() == [{"request_id": "R1", "elevator_id": "E1"},
                              {"request_id": "R2", "elevator_id": "E1"}]


def test_runtime_text_names_the_interpreter_and_its_version():
    text = server.runtime_text()
    version = ".".join([str(n) for n in sys.implementation.version[:3]])
    assert text == "%s %s on %s" % (sys.implementation.name, version, sys.platform)
