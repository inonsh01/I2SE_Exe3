"""How the simulator talks to an algorithm (D13, D10, research R7).

The simulator meets the algorithm only through these links, never by importing it (D14, P2).
"""
import socket
import time

from elevator_core.protocol import RESPONSE, AlgorithmSession, LineBuffer, classify, decode, encode

TIMEOUT_S = 5.0  # D10, a constant (P4)


def parse_address(text):
    """'host:port' -> (host, port). Raises ValueError if malformed."""
    host, sep, port = text.rpartition(":")
    if not sep or not host or not port.isdigit() or not 0 < int(port) < 65536:
        raise ValueError("expected HOST:PORT, got %r" % text)
    return host, int(port)


class AlgorithmLink:
    """Interface. `request` returns the reply dict, or None with the reason in `last_error`."""

    def __init__(self):
        self.last_error = None
        self.latencies_ms = []

    def send_config(self, config):
        raise NotImplementedError

    def send_state(self, state):
        raise NotImplementedError

    def request(self, request):
        raise NotImplementedError

    def close(self):
        pass


class InProcessAlgorithmLink(AlgorithmLink):
    """Tests only: wraps an allocator, with the same JSON round trip as the TCP path."""

    def __init__(self, allocator):
        AlgorithmLink.__init__(self)
        self._errors = []
        self.session = AlgorithmSession(allocator, on_error=self._errors.append)

    def send_config(self, config):
        self.session.handle_line(encode(config).rstrip(b"\n"))

    def send_state(self, state):
        self.session.handle_line(encode(state).rstrip(b"\n"))

    def request(self, request):
        self._errors.clear()
        start = time.perf_counter()
        reply = self.session.handle_line(encode(request).rstrip(b"\n"))
        if reply is None:
            self.last_error = "no response: " + ("; ".join(self._errors) or "algorithm gave none")
            return None
        self.latencies_ms.append((time.perf_counter() - start) * 1000.0)
        self.last_error = None
        return decode(encode(reply).rstrip(b"\n"))


class TcpAlgorithmLink(AlgorithmLink):
    """The real link: TCP, one JSON message per line (D13). Raises OSError if it cannot connect."""

    def __init__(self, host, port, timeout_s=TIMEOUT_S):
        AlgorithmLink.__init__(self)
        self.timeout_s = timeout_s
        self.sock = socket.create_connection((host, port), timeout=TIMEOUT_S)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.buffer = LineBuffer()
        self.closed = None  # reason, once the connection is gone

    def _send(self, msg):
        if self.closed:
            return False
        try:
            self.sock.sendall(encode(msg))
            return True
        except OSError as e:
            self.closed = "connection lost (%s)" % e
            return False

    def send_config(self, config):
        self._send(config)

    def send_state(self, state):
        self._send(state)

    def request(self, request):
        """Send and wait for the Response with the same request_id; others are ignored (R7)."""
        start = time.perf_counter()
        if not self._send(request):
            self.last_error = self.closed
            return None
        deadline = start + self.timeout_s
        while True:
            for line in self._lines(deadline):
                try:
                    msg = decode(line)
                except ValueError:
                    continue
                if classify(msg) == RESPONSE and msg["request_id"] == request["request_id"]:
                    self.latencies_ms.append((time.perf_counter() - start) * 1000.0)
                    self.last_error = None
                    return msg
            if self.closed:
                self.last_error = self.closed
                return None
            if time.perf_counter() >= deadline:
                self.last_error = "timeout: no response within %g s" % self.timeout_s
                return None

    def _lines(self, deadline):
        """Complete lines received before the deadline (possibly none)."""
        remaining = deadline - time.perf_counter()
        if remaining <= 0:
            return []
        self.sock.settimeout(remaining)
        try:
            chunk = self.sock.recv(4096)
        except socket.timeout:
            return []
        except OSError as e:
            self.closed = "connection lost (%s)" % e
            return []
        if not chunk:
            self.closed = "connection closed by the algorithm"
            return []
        return self.buffer.feed(chunk)

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass
