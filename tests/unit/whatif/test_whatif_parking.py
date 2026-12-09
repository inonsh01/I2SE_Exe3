"""What-if parking: an empty elevator goes to the lobby (011 US2, research R3)."""
from whatif_fixtures import building, lift, req, run, times


def test_empty_elevator_returns_to_the_lobby(tmp_path):
    config = building(lift("E1"))
    requests = [req("R1", 0.0, 0, 15), req("R2", 200.0, 0, 5)]
    sim, result, rows = run(tmp_path, config, requests, park=True)
    assert result.parking_trips == 2  # after R1 at 15, and again after R2 at 5
    assert times(rows, "PICKUP", "R2") == [202.0]  # waiting at the lobby: only the door opening


def test_without_parking_it_stays_where_it_stopped(tmp_path):
    config = building(lift("E1"))
    requests = [req("R1", 0.0, 0, 15), req("R2", 200.0, 0, 5)]
    _, result, rows = run(tmp_path, config, requests, park=False)
    assert result.parking_trips == 0
    assert times(rows, "PICKUP", "R2")[0] > 215.0  # comes down from floor 15 first


def test_no_parking_when_another_elevator_waits_at_the_lobby(tmp_path):
    config = building(lift("E1"), lift("E2", initial_floor=0))
    sim, result, _ = run(tmp_path, config, [req("R1", 0.0, 0, 15)], park=True)
    assert result.parking_trips == 0
    assert {e.id: e.floor for e in sim.elevators.values()} == {"E1": 15, "E2": 0}


def test_an_elevator_without_the_lobby_never_parks(tmp_path):
    config = building(lift("E1", floors={"min": 5, "max": 20}, initial_floor=5),
                      lift("E2", initial_floor=10))
    sim, result, _ = run(tmp_path, config, [req("R1", 0.0, 5, 15)], park=True)
    assert result.parking_trips == 0
    assert sim.elevators["E1"].floor == 15


def test_a_request_on_the_way_down_is_served(tmp_path):
    config = building(lift("E1"))
    # R1 ends at 15 around t = 30; on its way to the lobby E1 passes 8 at about t = 40
    requests = [req("R1", 0.0, 0, 15), req("R2", 38.0, 8, 2), req("R3", 39.0, 12, 14)]
    sim, result, rows = run(tmp_path, config, requests, park=True)
    assert result.parking_trips >= 1
    for rid in ("R2", "R3"):
        assert len(times(rows, "DROPOFF", rid)) == 1


def test_options_off_give_exactly_the_normal_simulator(tmp_path):
    from contract_io import load_config
    from elevator_core.allocation import SmartAllocator
    from generator import PATTERNS, RequestGenerator
    from simulator.links import InProcessAlgorithmLink
    from simulator.simulation import Simulation
    from whatif_fixtures import run as whatif_run
    import os

    config = load_config(os.path.join(os.path.dirname(__file__), "..", "..", "..", "contracts",
                                      "example.config.json"))
    requests = RequestGenerator(config, pattern=PATTERNS["up_peak"], duration_s=300).generate()
    normal = tmp_path / "normal.csv"
    Simulation(config, requests, InProcessAlgorithmLink(SmartAllocator()), normal,
               tmp_path / "n.log").run()
    whatif_run(tmp_path, config, requests, check=False)
    assert (tmp_path / "out.csv").read_bytes() == normal.read_bytes()
