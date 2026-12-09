"""Contract messages over a stream: classification by shape, JSON lines, session routing.

Runs unchanged on CPython and MicroPython (D11).
Design: decisions D13 (TCP, one JSON message per line, shape classification), D10 (errors
never stop the session); research.md R9.
"""
import json

CONFIG = "config"
REQUEST = "request"
STATE = "state"
RESPONSE = "response"
UNKNOWN = "unknown"


def classify(msg):
    """Recognize a contract message by its fields alone."""
    if "building" in msg:
        return CONFIG
    if "src" in msg:
        return REQUEST
    if "queue" in msg:
        return STATE
    if len(msg) == 2 and "request_id" in msg and "elevator_id" in msg:
        return RESPONSE
    return UNKNOWN


def encode(msg):
    """One JSON object as one UTF-8 line ending in a newline."""
    return (json.dumps(msg) + "\n").encode("utf-8")


def decode(line):
    """Parse one line into a dict. Raises ValueError if it is not a JSON object."""
    try:
        msg = json.loads(line.decode("utf-8"))
    except (ValueError, UnicodeError) as e:
        raise ValueError("malformed JSON line: " + str(e))
    if not isinstance(msg, dict):
        raise ValueError("JSON line is not an object")
    return msg


class LineBuffer:
    """Reassemble complete lines from arbitrary byte chunks."""

    def __init__(self):
        self.pending = b""

    def feed(self, chunk):
        """Return the complete lines in `chunk` plus earlier partial data, without the
        newline or a trailing carriage return. Empty lines are dropped."""
        data = self.pending + chunk
        parts = data.split(b"\n")
        self.pending = parts.pop()
        lines = []
        for part in parts:
            if part.endswith(b"\r"):
                part = part[:-1]
            if part:
                lines.append(part)
        return lines


def _print_error(message):
    print("protocol error: " + message)


class AlgorithmSession:
    """Route incoming messages to an Allocator. Replies only to requests (D13).

    Malformed lines, unknown shapes, unexpected responses and allocator exceptions are
    reported through `on_error` and produce no reply; the session keeps going (D10).
    """

    def __init__(self, allocator, on_error=None):
        self.allocator = allocator
        self.on_error = on_error if on_error is not None else _print_error

    def handle(self, msg):
        kind = classify(msg)
        try:
            if kind == CONFIG:
                self.allocator.on_config(msg)
            elif kind == STATE:
                self.allocator.on_state(msg)
            elif kind == REQUEST:
                elevator_id = self.allocator.on_request(msg)
                return {"request_id": msg["request_id"], "elevator_id": elevator_id}
            else:
                self.on_error("unexpected " + kind + " message: " + json.dumps(msg))
        except Exception as e:  # an allocator bug must not end the session
            self.on_error("allocator failed on " + kind + ": " + repr(e))
        return None

    def handle_line(self, line):
        try:
            msg = decode(line)
        except ValueError as e:
            self.on_error(str(e))
            return None
        return self.handle(msg)


class StreamSession:
    """One connection's handling: bytes in -> encoded reply bytes out (004 research R1).

    Shared by the PC server and the ESP32 firmware, which differ only in socket code (D14).
    """

    def __init__(self, allocator, on_error=None):
        self.session = AlgorithmSession(allocator, on_error)
        self.on_error = self.session.on_error
        self.buffer = LineBuffer()
        self.requests = 0
        self.answered = 0

    def feed(self, chunk):
        """Handle every complete line in order; return their replies joined (b"" if none)."""
        replies = []
        for line in self.buffer.feed(chunk):
            try:
                msg = decode(line)
            except ValueError as e:
                self.on_error(str(e))
                continue
            if classify(msg) == REQUEST:
                self.requests += 1
            reply = self.session.handle(msg)
            if reply is not None:
                self.answered += 1
                replies.append(encode(reply))
        return b"".join(replies)

    def close(self):
        """Report and drop a partial line left when the connection ends."""
        if self.buffer.pending:
            self.on_error("connection closed with %d bytes of an unfinished line"
                          % len(self.buffer.pending))
            self.buffer.pending = b""
