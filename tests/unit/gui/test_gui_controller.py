"""Playback controller (007 US2, research R3). No pygame needed."""
import pytest

from gui.controller import SPEEDS, ReplayController


def test_tick_advances_by_speed_only_while_playing():
    c = ReplayController(100.0, speed=10)
    assert c.tick(0.5) == 0.0                 # starts paused
    c.play()
    assert c.tick(0.5) == pytest.approx(5.0)
    c.pause()
    assert c.tick(1.0) == pytest.approx(5.0)
    c.toggle()
    assert c.playing


def test_clamped_and_pauses_at_the_end():
    c = ReplayController(30.0, speed=100)
    c.play()
    assert c.tick(1.0) == 30.0 and not c.playing
    c.seek(-5)
    assert c.t == 0.0
    c.seek(99)
    assert c.t == 30.0
    c.play()                                   # play at the end starts again
    assert c.t == 0.0 and c.playing


def test_speed_steps_and_bounds():
    c = ReplayController(10.0, speed=10)
    c.faster()
    assert c.speed == 20
    for _ in range(20):
        c.faster()
    assert c.speed == SPEEDS[-1] == 100
    for _ in range(20):
        c.slower()
    assert c.speed == SPEEDS[0] == 0.5
    with pytest.raises(ValueError):
        ReplayController(10.0, speed=3)


def test_jumps_restart_and_bar_seek():
    c = ReplayController(200.0)
    c.jump(60)
    c.jump(10)
    assert c.t == 70.0
    c.jump(-100)
    assert c.t == 0.0
    c.seek_fraction(0.25)
    assert c.t == 50.0
    c.seek_fraction(1.7)
    assert c.t == 200.0
    c.restart()
    assert c.t == 0.0


def test_keys_and_clicks():
    import gui_fixtures  # noqa: F401
    import pygame
    from gui.app import handle_click, handle_key
    from gui.view import progress_rect

    c = ReplayController(600.0)
    assert handle_key(c, pygame.K_SPACE) and c.playing
    handle_key(c, pygame.K_RIGHT)
    handle_key(c, pygame.K_RIGHT, shift=True)
    assert c.t == 70.0
    handle_key(c, pygame.K_LEFT)
    assert c.t == 60.0
    handle_key(c, pygame.K_UP)
    assert c.speed == 20
    handle_key(c, pygame.K_DOWN)
    handle_key(c, pygame.K_DOWN)
    assert c.speed == 5
    handle_key(c, pygame.K_HOME)
    assert c.t == 0.0
    c.jump(30)
    handle_key(c, pygame.K_r)
    assert c.t == 0.0
    assert handle_key(c, pygame.K_ESCAPE) is False and handle_key(c, pygame.K_q) is False
    size = (1280, 760)
    bar = progress_rect(size)
    handle_click(c, (bar.left + bar.width // 2, bar.centery), size)
    assert c.t == pytest.approx(300.0, abs=1.0)
    handle_click(c, (bar.left + 10, 100), size)            # not on the bar: ignored
    assert c.t == pytest.approx(300.0, abs=1.0)
