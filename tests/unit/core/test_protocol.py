"""Protocol: classification, JSON-line framing, LineBuffer, AlgorithmSession, Allocator
(FR-016..FR-020, D13, research R9), StreamSession (004 research R1). MicroPython-compatible style."""
from elevator_core.allocation import Allocator
from elevator_core.protocol import (
    CONFIG, REQUEST, RESPONSE, STATE, UNKNOWN,
    AlgorithmSession, LineBuffer, StreamSession, classify, decode, encode,
)

CONFIG_MSG = {"seed": 42, "building": {"name": "B", "floors": {"min": 0, "max": 9}, "elevators": []}}
STATE_MSG = {"elevator_id": "E1", "time_s": 1.0, "floor": 0, "queue": [3, 5]}
REQUEST_MSG = {"request_id": "R1", "time_s": 3.1, "src": 0, "dst": 7}
RESPONSE_MSG = {"request_id": "R1", "elevator_id": "E1"}


# --- classification -----------------------------------------------------------

def test_classify_the_four_shapes():
    assert classify(CONFIG_MSG) == CONFIG
    assert classify(REQUEST_MSG) == REQUEST
    assert classify(STATE_MSG) == STATE
    assert classify(RESPONSE_MSG) == RESPONSE


def test_classify_unknown():
    assert classify({"hello": 1}) == UNKNOWN
    assert classify({"request_id": "R1", "elevator_id": "E1", "extra": 1}) == UNKNOWN
    assert classify({}) == UNKNOWN


# --- framing ------------------------------------------------------------------

def test_encode_is_one_line():
    line = encode(REQUEST_MSG)
    assert isinstance(line, bytes)
    assert line.endswith(b"\n")
    assert line.count(b"\n") == 1


def test_decode_reverses_encode():
    for msg in (CONFIG_MSG, STATE_MSG, REQUEST_MSG, RESPONSE_MSG):
        assert decode(encode(msg)) == msg


def _raises_value_error(line):
    try:
        decode(line)
    except ValueError:
        return True
    return False


def test_decode_rejects_malformed_and_non_object():
    assert _raises_value_error(b"{not json")
    assert _raises_value_error(b"[1, 2]")
    assert _raises_value_error(b"\xff\xfe")


# --- LineBuffer -----------------------------------------------------------------

def test_message_split_across_three_chunks():
    buf = LineBuffer()
    line = encode(REQUEST_MSG)
    assert buf.feed(line[:5]) == []
    assert buf.feed(line[5:12]) == []
    out = buf.feed(line[12:])
    assert len(out) == 1
    assert decode(out[0]) == REQUEST_MSG


def test_two_and_a_half_messages_in_one_chunk():
    buf = LineBuffer()
    third = encode(RESPONSE_MSG)
    out = buf.feed(encode(STATE_MSG) + encode(REQUEST_MSG) + third[:7])
    assert [decode(x) for x in out] == [STATE_MSG, REQUEST_MSG]
    out = buf.feed(third[7:])
    assert [decode(x) for x in out] == [RESPONSE_MSG]


def test_empty_chunk_keeps_partial_data():
    buf = LineBuffer()
    line = encode(REQUEST_MSG)
    buf.feed(line[:4])
    assert buf.feed(b"") == []
    assert decode(buf.feed(line[4:])[0]) == REQUEST_MSG


def test_crlf_and_empty_lines():
    buf = LineBuffer()
    out = buf.feed(b'{"a": 1}\r\n\n\r\n{"b": 2}\n')
    assert out == [b'{"a": 1}', b'{"b": 2}']


# --- Allocator interface ---------------------------------------------------------

def _not_implemented(fn, arg):
    try:
        fn(arg)
    except NotImplementedError:
        return True
    return False


def test_allocator_base_methods_are_abstract():
    a = Allocator()
    assert _not_implemented(a.on_config, CONFIG_MSG)
    assert _not_implemented(a.on_state, STATE_MSG)
    assert _not_implemented(a.on_request, REQUEST_MSG)


# --- AlgorithmSession -------------------------------------------------------------

class Recorder(Allocator):
    def __init__(self):
        self.calls = []

    def on_config(self, config):
        self.calls.append(("config", config))

    def on_state(self, state):
        self.calls.append(("state", state["elevator_id"]))

    def on_request(self, request):
        self.calls.append(("request", request["request_id"]))
        return "E2"


def _session():
    errors = []
    rec = Recorder()
    return rec, errors, AlgorithmSession(rec, on_error=errors.append)


def test_session_routes_in_order_and_replies_only_to_requests():
    rec, errors, session = _session()
    state2 = {"elevator_id": "E2", "time_s": 1.0, "floor": 10, "queue": []}
    replies = [session.handle(m) for m in (CONFIG_MSG, STATE_MSG, state2, REQUEST_MSG)]
    assert replies == [None, None, None, {"request_id": "R1", "elevator_id": "E2"}]
    assert rec.calls == [("config", CONFIG_MSG), ("state", "E1"), ("state", "E2"), ("request", "R1")]
    assert errors == []


def test_session_handle_line():
    rec, errors, session = _session()
    reply = session.handle_line(encode(REQUEST_MSG).rstrip(b"\n"))
    assert reply == {"request_id": "R1", "elevator_id": "E2"}


def test_session_reports_bad_messages_and_keeps_going():
    rec, errors, session = _session()
    assert session.handle_line(b"{broken") is None
    assert session.handle({"hello": 1}) is None
    assert session.handle(RESPONSE_MSG) is None
    assert len(errors) == 3
    assert session.handle(REQUEST_MSG) == {"request_id": "R1", "elevator_id": "E2"}


def test_allocator_exception_is_reported_not_raised():
    class Broken(Allocator):
        def on_request(self, request):
            raise RuntimeError("boom")

    errors = []
    session = AlgorithmSession(Broken(), on_error=errors.append)
    assert session.handle(REQUEST_MSG) is None
    assert len(errors) == 1 and "boom" in errors[0]


# --- StreamSession (004) ------------------------------------------------------------

REPLY_R1 = encode({"request_id": "R1", "elevator_id": "E2"})
REQUEST_R2 = {"request_id": "R2", "time_s": 4.0, "src": 1, "dst": 5}
REPLY_R2 = encode({"request_id": "R2", "elevator_id": "E2"})


def _stream():
    errors = []
    return errors, StreamSession(Recorder(), on_error=errors.append)


def test_stream_replies_only_to_requests():
    errors, stream = _stream()
    assert stream.feed(encode(CONFIG_MSG)) == b""
    assert stream.feed(encode(STATE_MSG)) == b""
    assert stream.feed(encode(REQUEST_MSG)) == REPLY_R1
    assert errors == []


def test_stream_request_split_over_three_chunks():
    errors, stream = _stream()
    data = encode(REQUEST_MSG)
    assert stream.feed(data[:5]) == b""
    assert stream.feed(data[5:12]) == b""
    assert stream.feed(data[12:]) == REPLY_R1


def test_stream_two_requests_in_one_chunk():
    errors, stream = _stream()
    assert stream.feed(encode(REQUEST_MSG) + encode(REQUEST_R2)) == REPLY_R1 + REPLY_R2


def test_stream_crlf_and_empty_lines():
    errors, stream = _stream()
    data = b"\r\n\n" + encode(REQUEST_MSG).rstrip(b"\n") + b"\r\n"
    assert stream.feed(data) == REPLY_R1
    assert errors == []


def test_stream_malformed_line_between_requests():
    errors, stream = _stream()
    out = stream.feed(encode(REQUEST_MSG) + b"{broken\n" + encode(REQUEST_R2))
    assert out == REPLY_R1 + REPLY_R2
    assert len(errors) == 1


def test_stream_counters():
    errors, stream = _stream()
    stream.feed(encode(CONFIG_MSG) + encode(REQUEST_MSG) + encode(REQUEST_R2))
    assert stream.requests == 2 and stream.answered == 2


def test_stream_counters_when_allocator_fails():
    class Broken(Allocator):
        def on_request(self, request):
            raise RuntimeError("boom")

    errors = []
    stream = StreamSession(Broken(), on_error=errors.append)
    assert stream.feed(encode(REQUEST_MSG)) == b""
    assert stream.requests == 1 and stream.answered == 0
    assert len(errors) == 1


def test_stream_close_reports_leftover_once():
    errors, stream = _stream()
    stream.feed(b'{"request_id": "R1"')
    stream.close()
    assert len(errors) == 1
    stream.close()
    assert len(errors) == 1


def test_stream_close_without_leftover_is_silent():
    errors, stream = _stream()
    stream.feed(encode(REQUEST_MSG))
    stream.close()
    assert errors == []
