"""LiveSimulation (013 FR-002, research R1, R2, R5): paced, same files, decisions recorded."""
from live_fixtures import EXAMPLE, FlakyLink, live_run, normal_run, requests


def test_paced_run_writes_exactly_the_files_of_simulate(tmp_path):
    reqs = requests("up_peak", 300)
    failing = [reqs[3]["request_id"], reqs[10]["request_id"]]
    live_run(tmp_path, reqs, FlakyLink(failing))
    normal_run(tmp_path, reqs, FlakyLink(failing))
    assert (tmp_path / "live.csv").read_bytes() == (tmp_path / "normal.csv").read_bytes()
    assert (tmp_path / "live.log").read_bytes() == (tmp_path / "normal.log").read_bytes()
    assert b"timeout: no response within 5 s" in (tmp_path / "live.log").read_bytes()


def test_every_request_becomes_a_decision(tmp_path):
    reqs = requests("lunch", 300)
    fail = reqs[2]["request_id"]
    _, feed, _, result = live_run(tmp_path, reqs, FlakyLink([fail], reason="connection lost (x)"))
    assert len(feed.decisions) == result.requests
    bad = [d for d in feed.decisions if d.elevator_id is None]
    assert [(d.request_id, d.reason) for d in bad] == [(fail, "connection lost (x)")]
    assigned = {r["request_id"]: r["elevator_id"] for r in feed.rows if r["event"] == "ASSIGN"}
    for d in feed.decisions:
        if d.elevator_id is not None:
            assert assigned[d.request_id] == d.elevator_id and d.ms >= 0
    assert feed.state == "finished"


def test_the_clock_is_held_at_the_request_time_while_the_algorithm_decides(tmp_path):
    from live.clock import LiveClock
    from live.feed import LiveFeed
    from live.simulation import LiveSimulation
    from live_fixtures import FakeWall

    reqs = requests("interfloor", 120)
    wall = FakeWall()
    clock, feed = LiveClock(20, wall=wall), LiveFeed(EXAMPLE, reqs)
    seen = []
    link = FlakyLink(on_request=lambda r: seen.append((r["time_s"], clock.held, clock.now(),
                                                       feed.state)))
    LiveSimulation(EXAMPLE, reqs, link, tmp_path / "o.csv", tmp_path / "e.log", clock, feed,
                   sleep=wall.sleep).run()
    assert len(seen) == len(feed.decisions)
    for t, held, now, state in seen:
        assert held and abs(now - t) < 1e-9 and state == "waiting for the board"
    assert not clock.held


def test_closing_the_window_stops_the_run(tmp_path):
    reqs = requests("up_peak", 600)
    _, feed, _, result = live_run(tmp_path, reqs, FlakyLink(), stop_after=5)
    assert feed.state == "stopped"
    assert 5 <= len(feed.decisions) < len(reqs)
    assert (tmp_path / "live.csv").read_text().startswith("request_id,")  # closed and readable


def test_snapshots_follow_every_elevator(tmp_path):
    reqs = requests("up_peak", 120)
    _, feed, _, _ = live_run(tmp_path, reqs, FlakyLink())
    for e in EXAMPLE["building"]["elevators"]:
        snaps = feed.snapshots[e["id"]]
        assert snaps and all(a.time <= b.time for a, b in zip(snaps, snaps[1:]))
    assert feed.end_time >= max(r["time_s"] for r in feed.rows)
