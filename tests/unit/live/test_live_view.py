"""Live frames (013 US1, US2): building + ESP panel, drawn headless mid-run and at the end."""
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from live.timeline import LiveTimeline  # noqa: E402
from live.view import PANEL_W, decision_lines, display_time, render_live_frame  # noqa: E402
from live_fixtures import FlakyLink, live_run, requests  # noqa: E402

SIZE = (1280, 760)


def colors(surface, x0=0, x1=None):
    x1 = x1 or surface.get_width()
    return {tuple(surface.get_at((x, y)))[:3] for x in range(x0, x1, 7)
            for y in range(0, surface.get_height(), 7)}


def test_frame_mid_run_draws_the_building_and_the_panel(tmp_path):
    reqs = requests("up_peak", 600)
    fail = reqs[4]["request_id"]
    _, feed, clock, _ = live_run(tmp_path, reqs, FlakyLink([fail]), stop_after=12)
    tl = LiveTimeline(feed)
    surface = render_live_frame(tl, feed, feed.horizon, SIZE, 10, "192.168.4.1:5000", False)
    assert surface.get_size() == SIZE
    assert len(colors(surface, 0, SIZE[0] - PANEL_W)) > 8  # the building
    assert len(colors(surface, SIZE[0] - PANEL_W)) > 3  # the panel


def test_frame_after_the_end(tmp_path):
    reqs = requests("lunch", 120)
    _, feed, _, _ = live_run(tmp_path, reqs, FlakyLink())
    tl = LiveTimeline(feed)
    render_live_frame(tl, feed, tl.duration, SIZE, 10, "127.0.0.1:5055", False)


def test_decision_lines_newest_first_with_failures_marked(tmp_path):
    reqs = requests("up_peak", 300)
    fail = reqs[1]["request_id"]
    _, feed, _, _ = live_run(tmp_path, reqs, FlakyLink([fail], reason="timeout: no response within 5 s"))
    lines = decision_lines(feed, 400)
    assert lines[0][0].startswith(feed.decisions[-1].request_id)
    bad = [text for text, failed in lines if failed]
    assert len(bad) == 1 and bad[0].startswith(fail) and "timeout" in bad[0]
    good = [text for text, failed in lines if not failed][0]
    assert "->" in good and " ms" in good and ("E1" in good or "E2" in good)


def test_the_panel_shows_only_the_decisions_made_so_far(tmp_path):
    reqs = requests("lunch", 300)
    _, feed, _, _ = live_run(tmp_path, reqs, FlakyLink())
    t = feed.decisions[5].time_s
    lines = decision_lines(feed, 100, t)
    assert len(lines) == len([d for d in feed.decisions if d.time_s <= t])
    assert lines[0][0].startswith(feed.decisions[5].request_id) or feed.decisions[6].time_s == t


def test_display_time_never_runs_ahead_of_the_simulation(tmp_path):
    reqs = requests("lunch", 120)
    _, feed, _, _ = live_run(tmp_path, reqs, FlakyLink(), stop_after=3)
    feed.end_time = None  # as if still running
    tl = LiveTimeline(feed)
    assert display_time(1e9, feed, tl) == feed.horizon
    assert display_time(1.0, feed, tl) == 1.0
    feed.end_time = 50.0
    assert display_time(1e9, feed, tl) == tl.duration


def test_time_bar_never_covers_its_labels(tmp_path):
    import pygame

    from live.view import _bar
    reqs = requests("lunch", 120)
    _, feed, _, _ = live_run(tmp_path, reqs, FlakyLink())
    for size in ((1280, 760), (1000, 700)):
        bar, left, right = _bar(pygame.Surface(size), size, feed.last_request_s, feed, 20, False)
        assert left.right < bar.left and bar.right < right.left
