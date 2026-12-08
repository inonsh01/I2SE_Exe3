"""requests.csv and output.csv read/write (FR-005..FR-007, SC-002)."""
from pathlib import Path

import pytest

from contract_io import (
    ContractError,
    OutputCsvWriter,
    load_config,
    read_output,
    read_requests,
    write_requests,
)

REPO = Path(__file__).resolve().parents[3]
CONFIG = load_config(REPO / "contracts" / "example.config.json")
REQ = REPO / "tests" / "fixtures" / "requests"


def test_valid_requests_are_read_with_types():
    requests = read_requests(REQ / "valid.csv", CONFIG)
    assert [r["request_id"] for r in requests] == ["R1", "R2", "R3", "R4"]
    assert requests[0] == {"request_id": "R1", "time_s": 3.1, "src": 0, "dst": 7}
    assert requests[3]["src"] == -2


def test_header_only_file_has_no_requests():
    assert read_requests(REQ / "header_only.csv", CONFIG) == []


def test_windows_line_endings_are_accepted():
    assert len(read_requests(REQ / "crlf.csv", CONFIG)) == 2


def test_unsorted_file_names_the_first_out_of_order_row():
    with pytest.raises(ContractError) as info:
        read_requests(REQ / "unsorted.csv", CONFIG)
    message = str(info.value)
    assert "row 3" in message and "R2" in message


@pytest.mark.parametrize(
    "fixture, expected",
    [
        ("equal_time_wrong_order.csv", "R1"),
        ("src_equals_dst.csv", "rule 6"),
        ("no_elevator_serves.csv", "rule 6"),
        ("bad_header.csv", "header"),
        ("duplicate_id.csv", "R1"),
        ("bad_type.csv", "src"),
    ],
)
def test_broken_requests_are_rejected(fixture, expected):
    with pytest.raises(ContractError, match=expected):
        read_requests(REQ / fixture, CONFIG)


def test_requests_round_trip_with_three_decimals(tmp_path):
    requests = [
        {"request_id": "R2", "time_s": 9.85, "src": 0, "dst": 12},
        {"request_id": "R1", "time_s": 3.1, "src": 0, "dst": 7},
        {"request_id": "R3", "time_s": 9.85, "src": -2, "dst": 20},
    ]
    path = tmp_path / "requests.csv"
    write_requests(path, requests)
    assert path.read_text().splitlines() == [
        "request_id,time_s,src,dst",
        "R1,3.100,0,7",
        "R2,9.850,0,12",
        "R3,9.850,-2,20",
    ]
    back = read_requests(path, CONFIG)
    expected = sorted(requests, key=lambda r: (r["time_s"], r["request_id"]))
    for got, want in zip(back, expected):
        assert got["request_id"] == want["request_id"]
        assert abs(got["time_s"] - want["time_s"]) <= 0.001
        assert (got["src"], got["dst"]) == (want["src"], want["dst"])


def test_output_round_trip(tmp_path):
    path = tmp_path / "output.csv"
    with OutputCsvWriter(path) as out:
        out.write_row("R1", 3.1, 0, 7, "E1", "ASSIGN", 0)
        out.write_row("R1", 5.1, 0, 7, "E1", "PICKUP", 0)
        out.write_row("R1", 22.2167, 0, 7, "E1", "DROPOFF", 7)
    lines = path.read_text().splitlines()
    assert lines[0] == "request_id,time_s,src,dst,elevator_id,event,floor"
    assert lines[3] == "R1,22.217,0,7,E1,DROPOFF,7"
    rows = read_output(path)
    assert rows[1] == {
        "request_id": "R1", "time_s": 5.1, "src": 0, "dst": 7,
        "elevator_id": "E1", "event": "PICKUP", "floor": 0,
    }


def test_output_with_unknown_event_is_rejected(tmp_path):
    path = tmp_path / "output.csv"
    path.write_text(
        "request_id,time_s,src,dst,elevator_id,event,floor\nR1,3.100,0,7,E1,BOARD,0\n"
    )
    with pytest.raises(ContractError, match="BOARD"):
        read_output(path)


def test_writer_rejects_unknown_event(tmp_path):
    with OutputCsvWriter(tmp_path / "o.csv") as out:
        with pytest.raises(ContractError, match="BOARD"):
            out.write_row("R1", 3.1, 0, 7, "E1", "BOARD", 0)
