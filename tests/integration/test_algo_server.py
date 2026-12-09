"""Algorithm server over real TCP on localhost (004 US1, US2, SC-001..SC-004)."""
from pathlib import Path

import pytest

from elevator_core.allocation import ALGORITHMS, SmartAllocator
from elevator_core.protocol import encode
from server_fixtures import LineClient, load_json, running_server, wait_for

REPO = Path(__file__).resolve().parents[2]
EXAMPLE = load_json(REPO / "contracts" / "example.config.json")
VECTORS = sorted((REPO / "tests" / "vectors").glob("*.json"))
STATE_E1 = {"elevator_id": "E1", "time_s": 0.0, "floor": 0, "queue": []}
STATE_E2 = {"elevator_id": "E2", "time_s": 0.0, "floor": 10, "queue": []}
R1 = {"request_id": "R1", "time_s": 3.1, "src": 0, "dst": 7}
R2 = {"request_id": "R2", "time_s": 4.0, "src": 0, "dst": 15}


# --- Protocol (US1) -----------------------------------------------------------------------


def test_replies_only_to_the_request():
    with running_server(SmartAllocator) as server:
        client = LineClient(server.address)
        client.send(EXAMPLE)
        client.send(STATE_E1)
        client.send(STATE_E2)
        client.expect_silence()
        client.send(R1)
        reply = client.read_line()
        assert reply["request_id"] == "R1" and reply["elevator_id"] in ("E1", "E2")
        assert set(reply) == {"request_id", "elevator_id"}
        client.expect_silence()
        client.close()


@pytest.mark.parametrize("path", VECTORS, ids=[p.stem for p in VECTORS])
def test_shared_vector_over_tcp(path):
    vector = load_json(path)

    def factory():
        return ALGORITHMS[vector["algorithm"]](**vector.get("params", {}))

    with running_server(factory) as server:
        client = LineClient(server.address)
        for msg in vector["messages"]:
            client.send(msg)
        replies = [client.read_line() for _ in vector["expected"]]
        client.expect_silence()
        client.close()
    assert replies == vector["expected"]


def test_message_sent_one_byte_at_a_time():
    with running_server(SmartAllocator) as server:
        client = LineClient(server.address)
        for i, byte in enumerate(encode(EXAMPLE)):
            client.send_raw(bytes([byte]))
        client.send(R1)
        assert client.read_line()["request_id"] == "R1"
        client.close()


def test_everything_in_one_packet():
    with running_server(SmartAllocator) as server:
        client = LineClient(server.address)
        client.send_raw(encode(EXAMPLE) + encode(STATE_E1) + encode(STATE_E2) + encode(R1))
        assert client.read_line()["request_id"] == "R1"
        client.expect_silence()
        client.close()


# --- Robust sessions (US2) ----------------------------------------------------------------

import copy  # noqa: E402

TWO_GAPS = copy.deepcopy(EXAMPLE)
TWO_GAPS["building"]["elevators"][0].update(floors=[0, 1, 2], initial_floor=0)
TWO_GAPS["building"]["elevators"][1].update(floors=[0, 8, 9], initial_floor=0)


def errors_in(log):
    return [line for line in log if line.startswith("protocol error")]


def test_bad_lines_never_end_the_session():
    log = []
    bad = [b"not json\n", b"[1, 2]\n", encode({"hello": 1}),
           encode({"request_id": "R9", "elevator_id": "E1"})]
    with running_server(SmartAllocator, log.append) as server:
        client = LineClient(server.address)
        client.send(EXAMPLE)
        for i, line in enumerate(bad):
            client.send_raw(line)
            client.send(dict(R1, request_id="R%d" % (i + 1)))
            assert client.read_line()["request_id"] == "R%d" % (i + 1)
        client.close()
        assert wait_for(lambda: any("closed" in line for line in log))
    assert len(errors_in(log)) == len(bad)


def test_request_before_config_gets_no_reply():
    log = []
    with running_server(SmartAllocator, log.append) as server:
        client = LineClient(server.address)
        client.send(R1)
        client.expect_silence()
        client.send(EXAMPLE)
        client.send(R2)
        assert client.read_line()["request_id"] == "R2"
        client.close()
    assert len(errors_in(log)) == 1


def test_unanswerable_request_gets_no_reply():
    with running_server(SmartAllocator) as server:
        client = LineClient(server.address)
        client.send(TWO_GAPS)
        client.send({"request_id": "R1", "time_s": 1.0, "src": 1, "dst": 9})
        client.expect_silence()
        client.send({"request_id": "R2", "time_s": 2.0, "src": 0, "dst": 9})
        assert client.read_line() == {"request_id": "R2", "elevator_id": "E2"}
        client.close()


def test_disconnect_mid_line_then_new_client():
    log = []
    with running_server(SmartAllocator, log.append) as server:
        first = LineClient(server.address)
        first.send_raw(b'{"request_id": "R1", "ti')
        first.close()
        second = LineClient(server.address)
        second.send(EXAMPLE)
        second.send(R1)
        assert second.read_line()["request_id"] == "R1"
        second.close()
    assert any("unfinished line" in line for line in log)


def test_connect_and_close_without_data():
    with running_server(SmartAllocator) as server:
        LineClient(server.address).close()
        client = LineClient(server.address)
        client.send(EXAMPLE)
        client.send(R1)
        assert client.read_line()["request_id"] == "R1"
        client.close()


def test_each_connection_starts_fresh():
    vector = load_json(REPO / "tests" / "vectors" / "smart-worked-example.json")
    calls = []

    def factory():
        calls.append(1)
        return SmartAllocator(**vector.get("params", {}))

    with running_server(factory) as server:
        for _ in range(10):
            client = LineClient(server.address)
            for msg in vector["messages"]:
                client.send(msg)
            assert [client.read_line() for _ in vector["expected"]] == vector["expected"]
            client.close()
        assert wait_for(lambda: len(calls) == 10)


def test_second_client_waits_for_the_first():
    with running_server(SmartAllocator) as server:
        a = LineClient(server.address)
        a.send(EXAMPLE)
        a.send(R1)
        assert a.read_line()["request_id"] == "R1"
        b = LineClient(server.address)
        b.send(EXAMPLE)
        b.send(R2)
        b.expect_silence(0.3)
        a.close()
        assert b.read_line()["request_id"] == "R2"
        b.close()


def test_close_line_reports_counts():
    log = []
    with running_server(SmartAllocator, log.append) as server:
        client = LineClient(server.address)
        client.send(TWO_GAPS)
        client.send({"request_id": "R1", "time_s": 1.0, "src": 1, "dst": 9})
        client.send({"request_id": "R2", "time_s": 2.0, "src": 0, "dst": 9})
        client.read_line()
        client.close()
        assert wait_for(lambda: any("closed" in line for line in log))
    assert any(line.endswith("closed: 2 requests, 1 answered") for line in log)


# --- Latency (SC-003) ---------------------------------------------------------------------


def test_reply_latency_with_a_loaded_building():
    import statistics
    import sys
    import time

    sys.path.insert(0, str(REPO / "tests" / "unit"))
    from test_allocation_performance import loaded_allocator  # 4 elevators x 20 passengers

    with running_server(loaded_allocator) as server:
        client = LineClient(server.address)
        times = []
        for i in range(20):
            request = {"request_id": "N%d" % i, "time_s": 1.0 + i, "src": 3, "dst": 17}
            start = time.perf_counter()
            client.send(request)
            assert client.read_line()["request_id"] == request["request_id"]
            times.append(time.perf_counter() - start)
        client.close()
    assert statistics.median(times) < 0.050, times
