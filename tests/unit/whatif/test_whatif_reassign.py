"""What-if reassignment before pickup (011 US3, research R5)."""
import os

from elevator_core.allocation import SmartAllocator
from elevator_core.protocol import AlgorithmSession
from whatif.allocator import ReassigningSmart
from whatif_fixtures import building, lift, req, run

CONFIG = building(lift("E1"), lift("E2", initial_floor=20))


def session(allocator, messages):
    s = AlgorithmSession(allocator, on_error=lambda m: None)
    return [s.handle(m) for m in messages]


def state(eid, t, floor, queue):
    return {"elevator_id": eid, "time_s": t, "floor": floor, "queue": queue}


def crowded_e1():
    """R1 (8 -> 9) goes to E1 at floor 5; then five people 6 -> 20 join E1 ahead of R1, and E2
    has come to rest at floor 9."""
    smart = ReassigningSmart()
    msgs = [CONFIG, state("E1", 0.0, 5, []), state("E2", 0.0, 20, []), req("R1", 0.0, 8, 9)]
    replies = session(smart, msgs)
    assert replies[-1]["elevator_id"] == "E1"
    for n in range(2, 7):
        smart.models[0].commit(req("R%d" % n, 0.5, 6, 20))
    session(smart, [state("E2", 1.0, 9, [])])
    return smart


def test_a_passenger_is_moved_when_another_elevator_is_clearly_better():
    smart = crowded_e1()
    assert smart.reconsider("R1", 1.0, margin_s=5.0) == "E2"
    e1, e2 = smart.models
    assert "R1" not in [p.request_id for p in e1.passengers]
    assert "R1" in [p.request_id for p in e2.passengers]
    assert e1.queue.as_list() == [6, 20]  # 8 and 9 were only R1's
    assert e2.queue.serves(8, 9)


def test_no_move_when_the_saving_is_below_the_margin():
    smart = crowded_e1()
    assert smart.reconsider("R1", 1.0, margin_s=1e9) is None
    assert "R1" in [p.request_id for p in smart.models[0].passengers]


def test_unknown_or_boarded_passengers_are_not_moved():
    smart = crowded_e1()
    assert smart.reconsider("R99", 1.0, margin_s=0.0) is None
    smart.models[0].passengers[0].status = "on_board"
    assert smart.reconsider("R1", 1.0, margin_s=0.0) is None


def test_reassignment_needs_reassigning_smart(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        run(tmp_path, CONFIG, [req("R1", 0.0, 0, 5)], allocator=SmartAllocator(), reassign=True)


def example_requests(pattern="up_peak", duration=600, seed=None):
    from contract_io import load_config
    from generator import PATTERNS, RequestGenerator
    config = load_config(os.path.join(os.path.dirname(__file__), "..", "..", "..", "contracts",
                                      "example.config.json"))
    if seed is not None:
        config["seed"] = seed
    return config, RequestGenerator(config, pattern=PATTERNS[pattern], duration_s=duration).generate()


def test_random_runs_with_reassignment_pass_the_checker(tmp_path):
    for pattern, seed in (("up_peak", 1), ("lunch", 2), ("down_peak", 3)):
        config, requests = example_requests(pattern, seed=seed)
        _, result, rows = run(tmp_path, config, requests, allocator=ReassigningSmart(),
                              reassign=True)
        assert result.moves > 0, pattern
        assert len([r for r in rows if r["event"] == "ASSIGN"]) == result.requests


def test_both_options_together_pass_the_checker(tmp_path):
    config, requests = example_requests("up_peak", seed=4)
    _, result, _ = run(tmp_path, config, requests, allocator=ReassigningSmart(), reassign=True,
                       park=True)
    assert result.moves > 0 and result.parking_trips > 0


def test_reassignment_that_never_moves_changes_nothing(tmp_path):
    from simulator.links import InProcessAlgorithmLink
    from simulator.simulation import Simulation
    config, requests = example_requests("lunch", duration=300, seed=5)
    normal = tmp_path / "normal.csv"
    Simulation(config, requests, InProcessAlgorithmLink(SmartAllocator()), normal,
               tmp_path / "n.log").run()
    _, result, _ = run(tmp_path, config, requests, allocator=ReassigningSmart(), reassign=True,
                       move_margin_s=1e9, check=False)
    assert result.moves == 0
    assert (tmp_path / "out.csv").read_bytes() == normal.read_bytes()
