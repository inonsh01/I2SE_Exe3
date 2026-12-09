"""Loading a run and linking attempts into journeys (006 foundation, research R1, D4)."""
import pytest

from analysis.run import RunData, passenger_of, read_errors
from analysis_fixtures import CONFIG_PATH, GOLDEN, trip, write_errors, write_output
from contract_io import ContractError


def test_passenger_of_links_only_known_bases():
    known = {"R5", "R5-2", "ROOM"}
    assert passenger_of("R5", known) == ("R5", 1)
    assert passenger_of("R5-2", known) == ("R5", 2)
    assert passenger_of("R5-3", known) == ("R5", 3)
    assert passenger_of("ROOM-2", {"ROOM-2"}) == ("ROOM-2", 1)     # base not in the run
    assert passenger_of("R5-1", known) == ("R5-1", 1)              # attempts start at 2
    assert passenger_of("R5-x", known | {"R5-x"}) == ("R5-x", 1)


def test_load_golden(tmp_path):
    run = RunData.load(CONFIG_PATH, write_output(tmp_path / "o.csv", GOLDEN))
    assert run.errors is None
    [journey] = run.journeys
    assert (journey.passenger_id, journey.src, journey.dst) == ("R1", 0, 7)
    assert [a.request_id for a in journey.attempts] == ["R1"]
    assert journey.delivered
    assert (journey.assign_time, journey.pickup_time, journey.dropoff_time) == (3.1, 5.1, 22.217)


def test_retry_chain_is_one_journey(tmp_path):
    rows = (trip("R5", 0, 9, 10.0) + trip("R6", 0, 4, 11.0, 13.0, 20.0)
            + trip("R5-2", 0, 9, 16.5, 40.0, 70.0, elevator="E2"))
    rows.sort(key=lambda r: r[1])
    run = RunData.load(CONFIG_PATH, write_output(tmp_path / "o.csv", rows))
    assert [j.passenger_id for j in run.journeys] == ["R5", "R6"]
    r5 = run.journeys[0]
    assert [(a.request_id, a.number) for a in r5.attempts] == [("R5", 1), ("R5-2", 2)]
    assert (r5.assign_time, r5.pickup_time, r5.dropoff_time) == (10.0, 40.0, 70.0)


def test_failed_attempt_from_errors_log(tmp_path):
    rows = trip("R1", 0, 5, 1.0) + trip("R2", 0, 6, 2.0, 4.0, 15.0)
    out = write_output(tmp_path / "o.csv", sorted(rows, key=lambda r: r[1]))
    log = write_errors(tmp_path / "e.log", [("R1-2", 5.5, "timeout: no response within 5 s"),
                                            ("R3", 7.0, "invalid response: unknown elevator")])
    run = RunData.load(CONFIG_PATH, out, log)
    assert run.errors == [("R1-2", 5.5, "timeout: no response within 5 s"),
                          ("R3", 7.0, "invalid response: unknown elevator")]
    by_id = {j.passenger_id: j for j in run.journeys}
    assert [(a.request_id, a.failed) for a in by_id["R1"].attempts] == [("R1", False), ("R1-2", True)]
    assert not by_id["R1"].delivered and by_id["R1"].dropoff_time is None
    assert by_id["R3"].attempts[0].failed and by_id["R3"].assign_time is None


def test_read_errors_checks_header(tmp_path):
    bad = tmp_path / "e.log"
    bad.write_text("id,time,why\n")
    with pytest.raises(ContractError):
        read_errors(bad)


def test_empty_run(tmp_path):
    run = RunData.load(CONFIG_PATH, write_output(tmp_path / "o.csv", []))
    assert run.journeys == [] and run.rows == []
