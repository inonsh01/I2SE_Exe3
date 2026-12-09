"""Event source and replay timeline (007 foundation + US1, D15, D22, research R1, R2)."""
import pytest

from contract_io import ContractError
from elevator_core.rules import ElevatorSpec, MotionModel
from gui.source import FileEventSource
from gui.timeline import ReplayTimeline
from gui_fixtures import CONFIG_PATH, GOLDEN, example, trip, write_output

E1 = ElevatorSpec.from_dict(example()["building"]["elevators"][0])
E2 = ElevatorSpec.from_dict(example()["building"]["elevators"][1])
M1 = MotionModel(E1)


def test_file_event_source(tmp_path):
    source = FileEventSource(CONFIG_PATH, write_output(tmp_path / "o.csv", GOLDEN))
    assert source.config()["building"]["name"] == "Ariel Tower"
    assert [(r["request_id"], r["event"]) for r in source.rows()] == [
        ("R1", "ASSIGN"), ("R1", "PICKUP"), ("R1", "DROPOFF")]
    assert source.name == "o"
    bad = tmp_path / "bad.csv"
    bad.write_text("nope\n")
    with pytest.raises(ContractError):
        FileEventSource(CONFIG_PATH, bad)


def test_golden_positions():
    tl = ReplayTimeline(example(), GOLDEN)
    pos = lambda t: tl.elevator_position("E1", t)  # noqa: E731
    assert pos(0.0) == 0 and pos(8.8) == pytest.approx(0.0)
    for t in (9.5, 12.0, 15.3, 19.0):
        assert pos(t) == pytest.approx(M1.position_at(0, 7, t - 8.8), abs=1e-3)
    assert pos(20.217) == pytest.approx(7.0) and pos(25.0) == 7
    assert tl.elevator_position("E2", 10.0) == 10          # E2 never moves: initial floor


def test_golden_door_states():
    tl = ReplayTimeline(example(), GOLDEN)
    assert tl.door_state("E1", 1.0) == ("idle", 0.0)
    assert tl.door_state("E1", 4.1) == ("opening", pytest.approx(0.5))   # 3.1 -> 5.1
    assert tl.door_state("E1", 5.5) == ("open", 1.0)
    assert tl.door_state("E1", 7.55) == ("closing", pytest.approx(0.5, abs=1e-3))  # 6.3 -> 8.8
    assert tl.door_state("E1", 12.0) == ("moving", 0.0)
    assert tl.door_state("E1", 21.217) == ("opening", pytest.approx(0.5))
    assert tl.door_state("E1", 30.0) == ("open", 1.0)                    # last stop stays open
    assert tl.door_state("E2", 30.0) == ("idle", 0.0)


def test_counts_with_a_retry_chain():
    rows = (trip("R5", 0, 9, 10.0) + trip("R5-2", 0, 9, 16.5, 40.0, 70.0)
            + trip("R6", 0, 12, 11.0, 13.0, 30.0, elevator="E2"))
    tl = ReplayTimeline(example(), rows)
    assert tl.passengers == 2
    assert [tl.waiting_at(0, t) for t in (9.0, 10.0, 12.0, 20.0, 40.0)] == [0, 1, 2, 1, 0]
    assert tl.onboard("E2", 20.0) == 1 and tl.onboard("E2", 30.0) == 0
    assert tl.onboard("E1", 50.0) == 1
    assert tl.delivered_by(29.9) == 0 and tl.delivered_by(30.0) == 1 and tl.delivered_by(70) == 2
    assert tl.average_wait_by(12.0) is None
    assert tl.average_wait_by(13.0) == pytest.approx(2.0)
    assert tl.average_wait_by(40.0) == pytest.approx((2.0 + 30.0) / 2)   # retry wait included


def test_never_picked_up_waits_until_the_end():
    tl = ReplayTimeline(example(), trip("R1", 3, 9, 1.0))
    assert tl.waiting_at(3, tl.duration) == 1


def test_initial_floor_and_join_open_doors_group():
    # E2 starts at 10; R1 joins open doors at 0 a little after R2 (a second group, same stop)
    rows = (trip("R2", 0, 12, 1.0, 14.133, 40.0, elevator="E2")
            + trip("R1", 0, 15, 14.5, 14.5, 45.0, elevator="E2"))
    tl = ReplayTimeline(example(), rows)
    m2 = MotionModel(E2)
    arrive0 = 14.133 - 1.8
    assert tl.elevator_position("E2", arrive0 - m2.travel_time(10) - 0.1) == 10
    assert tl.elevator_position("E2", arrive0) == pytest.approx(0.0)
    assert tl.door_state("E2", 14.3) == ("open", 1.0)                    # one stop, not two
    assert tl.elevator_position("E2", 40.0 - 1.8) == pytest.approx(12.0)


def test_impossible_file_never_goes_back_in_time():
    rows = trip("R1", 0, 7, 3.1, 5.1, 9.0)          # 7 floors in under 4 s: impossible
    tl = ReplayTimeline(example(), rows)
    positions = [tl.elevator_position("E1", 5.1 + i * 0.1) for i in range(30)]
    assert positions == sorted(positions) and positions[-1] == pytest.approx(7.0)
    assert tl.elevator_position("E1", 7.0) == pytest.approx(7.0)


def test_empty_run():
    tl = ReplayTimeline(example(), [])
    assert tl.passengers == 0 and tl.duration == 5.0
    assert tl.elevator_position("E1", 3.0) == 0 and tl.elevator_position("E2", 3.0) == 10


def test_duration_is_last_event_plus_five():
    assert ReplayTimeline(example(), GOLDEN).duration == pytest.approx(27.217)


def test_real_run_reaches_every_stop_on_time(tmp_path):
    from elevator_core.allocation import SmartAllocator
    from generator import PATTERNS, RequestGenerator
    from simulator.links import InProcessAlgorithmLink
    from simulator.simulation import Simulation

    config = example()
    requests = RequestGenerator(config, pattern=PATTERNS["lunch"], duration_s=600).generate()
    out = tmp_path / "o.csv"
    Simulation(config, requests, InProcessAlgorithmLink(SmartAllocator()), out,
               tmp_path / "e.log").run()
    source = FileEventSource(CONFIG_PATH, out)
    tl = ReplayTimeline(source.config(), source.rows())
    door_open = {e["id"]: e["door_open_s"] for e in config["building"]["elevators"]}
    checked = 0
    for r in source.rows():
        if r["event"] != "ASSIGN":
            assert tl.elevator_position(r["elevator_id"], r["time_s"]) == pytest.approx(
                r["floor"], abs=1e-3)
            state, _ = tl.door_state(r["elevator_id"], r["time_s"])
            assert state in ("open", "closing"), (r, state)
            checked += 1
    assert checked > 100
    for elevator in ("E1", "E2"):          # moving never jumps: positions are continuous
        last = None
        for i in range(int(tl.duration * 10)):
            p = tl.elevator_position(elevator, i / 10)
            if last is not None:
                assert abs(p - last) <= 0.13, (elevator, i / 10, last, p)
            last = p
