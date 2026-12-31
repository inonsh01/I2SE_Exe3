"""TcpAlgorithmServer and the algorithm choice (research R2-R4).

The per-connection work is the shared StreamSession (elevator_core.protocol), so this module
holds only PC socket code (D14).
"""
import socket

from elevator_core.allocation import ALGORITHMS
from elevator_core.protocol import StreamSession

_POLL_S = 0.2  # how often blocking calls wake up to notice stop()
_RECV_BYTES = 4096


def make_allocator(name="smart", use_priority=True, use_capacity=True, learn_weight=0.0):
    """A new allocator for one connection (FR-007, FR-010). Switches apply to smart only."""
    if name not in ALGORITHMS:
        raise ValueError("unknown algorithm %r (choose from %s)" % (name, ", ".join(sorted(ALGORITHMS))))
    if name != "smart":
        if not (use_priority and use_capacity) or learn_weight:
            raise ValueError("--no-priority, --no-capacity and --learn apply only to the smart "
                             "algorithm")
        return ALGORITHMS[name]()
    if learn_weight < 0:
        raise ValueError("--learn must be 0 or more")
    return ALGORITHMS[name](use_priority=use_priority, use_capacity=use_capacity,
                            learn_weight=learn_weight)


def describe(name, use_priority, use_capacity, learn_weight=0.0):
    """Human-readable algorithm name for the start line, e.g. "smart, no priority"."""
    parts = [name]
    if name == "smart":
        if not use_priority:
            parts.append("no priority")
        if not use_capacity:
            parts.append("no capacity")
        if learn_weight:
            parts.append("learn %g" % learn_weight)
    return ", ".join(parts)


def _print_line(line):
    print(line, flush=True)


class TcpAlgorithmServer:
    """Serve contract JSON lines over TCP, one connection at a time (D13, FR-008).

    Each connection gets a new allocator from `allocator_factory` (FR-007).
    """

    def __init__(self, allocator_factory, host="0.0.0.0", port=5000, log=None):
        self.allocator_factory = allocator_factory
        self.host = host
        self.port = port
        self.log = log if log is not None else _print_line
        self.listener = None
        self._stopping = False

    @property
    def address(self):
        """The actual (host, port) after bind(); the port is the real one when 0 was asked."""
        return self.listener.getsockname()[:2]

    def bind(self):
        """Open the listening socket. Raises OSError if the address is unavailable."""
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((self.host, self.port))
            listener.listen(5)
            listener.settimeout(_POLL_S)
        except OSError:
            listener.close()
            raise
        self.listener = listener

    def serve_forever(self):
        """Accept and serve connections until stop() is called."""
        if self.listener is None:
            self.bind()
        while not self._stopping:
            try:
                conn, peer = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                if self._stopping:
                    break
                raise
            self._serve_connection(conn, peer)

    def _serve_connection(self, conn, peer):
        name = "%s:%d" % peer[:2]
        self.log("connection from " + name)
        stream = StreamSession(self.allocator_factory(),
                               on_error=lambda message: self.log("protocol error: " + message))
        try:
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            conn.settimeout(_POLL_S)
            while not self._stopping:
                try:
                    chunk = conn.recv(_RECV_BYTES)
                except socket.timeout:
                    continue
                if not chunk:
                    break
                replies = stream.feed(chunk)
                if replies:
                    conn.sendall(replies)
        except (ConnectionResetError, BrokenPipeError) as e:
            self.log("connection from %s lost: %s" % (name, e))
        finally:
            stream.close()
            conn.close()
            self.log("connection from %s closed: %d requests, %d answered"
                     % (name, stream.requests, stream.answered))

    def stop(self):
        """Ask serve_forever to return (thread-safe); it notices within about 0.2 s."""
        self._stopping = True

    def close(self):
        if self.listener is not None:
            self.listener.close()
            self.listener = None
