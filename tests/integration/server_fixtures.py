"""Helpers for the algorithm server tests: a background server and a line client."""
import contextlib
import json
import socket
import threading
import time

from elevator_core.protocol import LineBuffer, decode, encode


@contextlib.contextmanager
def running_server(factory, log=None):
    """Run a TcpAlgorithmServer on 127.0.0.1:<free port> in a daemon thread."""
    from algo_server import TcpAlgorithmServer

    server = TcpAlgorithmServer(factory, host="127.0.0.1", port=0,
                                log=log if log is not None else (lambda line: None))
    server.bind()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.stop()
        thread.join(timeout=5)
        server.close()


class LineClient:
    """A test client that speaks JSON lines."""

    def __init__(self, address, timeout=5.0):
        self.sock = socket.create_connection(address, timeout=timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.buffer = LineBuffer()
        self.lines = []

    def send(self, msg):
        self.sock.sendall(encode(msg))

    def send_raw(self, data):
        self.sock.sendall(data)

    def read_line(self):
        while not self.lines:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("server closed the connection")
            self.lines.extend(self.buffer.feed(chunk))
        return decode(self.lines.pop(0))

    def expect_silence(self, seconds=0.2):
        """Assert that nothing arrives within `seconds`."""
        assert not self.lines, "unexpected line: %r" % self.lines[0]
        self.sock.settimeout(seconds)
        try:
            chunk = self.sock.recv(4096)
        except socket.timeout:
            chunk = None
        finally:
            self.sock.settimeout(5.0)
        assert not chunk, "unexpected data: %r" % chunk

    def close(self):
        self.sock.close()


def wait_for(predicate, timeout=2.0):
    """Poll until predicate() is true (used to wait for log lines)."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def load_json(path):
    with open(path) as f:
        return json.load(f)
