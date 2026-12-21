"""LiveTimeline (013 research R1): the replay's queries from the running simulation's feed."""
import pytest

from gui.timeline import ReplayTimeline
from live.timeline import LiveTimeline
from live_fixtures import EXAMPLE, FlakyLink, live_run, requests

IDS = [e["id"] for e in EXAMPLE["building"]["elevators"]]
SPEED = {e["id"]: e["max_speed_floors_per_s"] for e in EXAMPLE["building"]["elevators"]}


@pytest.fixture(scope="module")
def finished(tmp_path_factory):
    reqs = requests("up_peak", 300)
    _, feed, _, _ = live_run(tmp_path_factory.mktemp("live"), reqs, FlakyLink())
    return feed, LiveTimeline(feed), ReplayTimeline(EXAMPLE, feed.rows)


def test_cars_are_at_the_right_floor_with_doors_open_at_every_pickup(finished):
    feed, live, replay = finished
    for r in feed.rows:
        if r["event"] in ("PICKUP", "DROPOFF"):
            t = r["time_s"] + 1e-6
            assert live.elevator_position(r["elevator_id"], t) == pytest.approx(r["floor"])
            assert live.door_state(r["elevator_id"], t)[0] in ("open", "closing")


def test_cars_never_jump_not_even_when_a_trip_gets_a_closer_target(finished):
    feed, live, _ = finished
    dt = 0.05
    for eid in IDS:
        previous = live.elevator_position(eid, 0.0)
        t = dt
        while t < feed.end_time:
            now = live.elevator_position(eid, t)
            assert abs(now - previous) <= SPEED[eid] * dt + 1e-6, (eid, t)
            previous, t = now, t + dt


def test_positions_match_the_replay_while_moving(finished):
    feed, live, replay = finished
    t, worst = 0.0, 0.0
    while t < feed.end_time:
        for eid in IDS:
            trip, snap = replay.tracks[eid]._trip_at(t), feed.latest(eid, t)
            # the replay cannot see a stop with no rows, so compare only the same trip
            if trip and snap.phase == "moving" and (trip.from_floor, trip.to_floor) == (
                    snap.trip_from, snap.target):
                worst = max(worst, abs(live.elevator_position(eid, t)
                                       - replay.elevator_position(eid, t)))
        t += 0.25
    assert worst < 0.05


def test_counts_match_the_replay(finished):
    feed, live, replay = finished
    times = sorted({round(r["time_s"], 3) for r in feed.rows})
    for a, b in zip(times, times[1:]):
        t = (a + b) / 2
        assert live.delivered_by(t) == replay.delivered_by(t)
        assert live.average_wait_by(t) == pytest.approx(replay.average_wait_by(t)) \
            if replay.average_wait_by(t) is not None else live.average_wait_by(t) is None
        for eid in IDS:
            assert live.onboard(eid, t) == replay.onboard(eid, t), (eid, t)
        for floor in (-2, 0, 5, 10, 15, 20):
            assert live.waiting_at(floor, t) == replay.waiting_at(floor, t), (floor, t)


def test_a_run_in_progress_can_be_drawn(tmp_path):
    reqs = requests("up_peak", 600)
    _, feed, _, _ = live_run(tmp_path, reqs, FlakyLink(), stop_after=8)
    live = LiveTimeline(feed)
    assert live.passengers == len(reqs)
    assert live.duration >= feed.horizon
    for eid in IDS:
        live.elevator_position(eid, feed.horizon)
        live.door_state(eid, feed.horizon)
