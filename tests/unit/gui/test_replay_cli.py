"""The `replay` command (007 US4, contracts/cli.md). The window itself is checked by hand."""
import subprocess
import sys

import gui_fixtures  # noqa: F401
from gui.cli import main
from gui_fixtures import CONFIG_PATH, GOLDEN, trip, write_output

PNG = b"\x89PNG\r\n\x1a\n"


def run(argv):
    try:
        return main(argv)
    except SystemExit as e:
        return e.code


def test_screenshot(tmp_path, capsys):
    out = write_output(tmp_path / "smart.csv", GOLDEN)
    png = tmp_path / "frame.png"
    assert run(["--config", str(CONFIG_PATH), "--output", str(out), "--screenshot", str(png),
                "--at", "12"]) == 0
    assert png.read_bytes()[:8] == PNG
    assert capsys.readouterr().out.strip() == "wrote %s" % png


def test_screenshot_of_a_comparison(tmp_path):
    a = write_output(tmp_path / "smart.csv", GOLDEN)
    b = write_output(tmp_path / "nearest.csv", trip("R1", 0, 7, 3.1, 30.0, 50.0, elevator="E1"))
    png = tmp_path / "pair.png"
    assert run(["--config", str(CONFIG_PATH), "--output", str(a), "--compare", str(b),
                "--screenshot", str(png)]) == 0
    assert png.stat().st_size > 5000


def test_invalid_input_exits_2(tmp_path, capsys):
    out = write_output(tmp_path / "o.csv", GOLDEN)
    bad = tmp_path / "bad.csv"
    bad.write_text("nope\n")
    assert run(["--config", str(CONFIG_PATH), "--output", str(bad)]) == 2
    assert run(["--config", str(CONFIG_PATH), "--output", str(out), "--speed", "3"]) == 2
    assert run(["--config", str(CONFIG_PATH), "--output", str(out), "--at", "5"]) == 2
    assert "replay: error" in capsys.readouterr().err


def test_python_dash_m_help():
    result = subprocess.run([sys.executable, "-m", "gui", "--help"], capture_output=True, text=True)
    assert result.returncode == 0 and "--screenshot" in result.stdout


def test_window_loop_runs_and_quits(monkeypatch):
    """The real loop, headless: a few frames with keys and a click, then the window is closed."""
    import pygame

    from gui import app
    from gui.timeline import ReplayTimeline
    from gui_fixtures import example

    script = [[pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0)], [],
              [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP, mod=0)],
              [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(640, 735))], [],
              [pygame.event.Event(pygame.QUIT)]]
    frames = []
    monkeypatch.setattr(pygame.event, "get", lambda: script.pop(0) if script else
                        [pygame.event.Event(pygame.QUIT)])
    real_flip = pygame.display.flip
    monkeypatch.setattr(pygame.display, "flip", lambda: (frames.append(1), real_flip()))
    app.run([("smart", ReplayTimeline(example(), GOLDEN))], speed=10)
    assert len(frames) == 6       # one per loop pass, the last one included
