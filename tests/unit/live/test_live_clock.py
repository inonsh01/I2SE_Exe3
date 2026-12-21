"""LiveClock (013 research R4): simulated time = wall time x speed, held without jumps."""
import pytest

from live.clock import LiveClock


class Wall:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def test_runs_at_the_speed():
    wall = Wall()
    clock = LiveClock(10, wall=wall)
    assert clock.now() == 0.0
    wall.t += 1.5
    assert clock.now() == pytest.approx(15.0)


def test_hold_freezes_at_the_given_time_and_release_continues_from_there():
    wall = Wall()
    clock = LiveClock(10, wall=wall)
    wall.t += 1.0
    clock.hold_at(9.5)  # the event's time, not the slightly later now()
    wall.t += 3.0
    assert clock.now() == 9.5
    clock.release()
    wall.t += 0.1
    assert clock.now() == pytest.approx(10.5)


def test_pause_and_resume_do_not_jump():
    wall = Wall()
    clock = LiveClock(2, wall=wall)
    wall.t += 1
    clock.pause()
    wall.t += 10
    assert clock.now() == pytest.approx(2.0) and clock.paused
    clock.resume()
    wall.t += 1
    assert clock.now() == pytest.approx(4.0)


def test_held_and_paused_need_both_released():
    wall = Wall()
    clock = LiveClock(1, wall=wall)
    clock.hold_at(0.0)
    clock.pause()
    clock.release()
    wall.t += 5
    assert clock.now() == 0.0
    clock.resume()
    wall.t += 1
    assert clock.now() == pytest.approx(1.0)


def test_speed_change_keeps_the_time():
    wall = Wall()
    clock = LiveClock(10, wall=wall)
    wall.t += 1
    clock.set_speed(1)
    assert clock.now() == pytest.approx(10.0)
    wall.t += 1
    assert clock.now() == pytest.approx(11.0)


def test_wait_until_sleeps_until_the_time_or_stop():
    wall = Wall()
    clock = LiveClock(10, wall=wall)
    naps = []

    def sleep(s):
        naps.append(s)
        wall.t += s

    assert clock.wait_until(5.0, sleep=sleep, stopped=lambda: False)
    assert clock.now() >= 5.0 and sum(naps) == pytest.approx(0.5, abs=0.02)
    assert not clock.wait_until(1e9, sleep=sleep, stopped=lambda: len(naps) > 20)
