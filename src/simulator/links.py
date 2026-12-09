"""How the simulator talks to an algorithm (D13, D10, research R7).

The simulator meets the algorithm only through these links, never by importing it (D14, P2).
"""
import time

from elevator_core.protocol import AlgorithmSession, decode, encode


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
