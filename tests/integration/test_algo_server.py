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
