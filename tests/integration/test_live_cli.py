"""The `live` command end to end (013 FR-001, SC-002): against the real firmware code on the PC,
same files as `simulate`, a screenshot, and the error paths."""
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pytest  # noqa: E402

from contract_io import write_requests  # noqa: E402
from firmware_fixtures import CONFIG, INTERPRETERS, free_port, running_firmware  # noqa: E402
from generator import PATTERNS, RequestGenerator  # noqa: E402
from contract_io import load_config  # noqa: E402
from live.cli import main as live  # noqa: E402
from simulator.cli import main as simulate  # noqa: E402


@pytest.fixture
def request_file(tmp_path):
    config = load_config(CONFIG)
    reqs = RequestGenerator(config, pattern=PATTERNS["lunch"], duration_s=240).generate()
    path = tmp_path / "requests.csv"
    write_requests(path, reqs)
    return path


@pytest.mark.parametrize("interpreter", INTERPRETERS)
def test_live_against_the_firmware_gives_the_simulate_files(tmp_path, request_file, interpreter):
    with running_firmware(interpreter) as (port, _log):
        algo = "127.0.0.1:%d" % port
        png = tmp_path / "frame.png"
        assert live(["--config", CONFIG, "--requests", str(request_file), "--algo", algo,
                     "--out", str(tmp_path / "live.csv"), "--errors", str(tmp_path / "live.log"),
                     "--screenshot", str(png), "--at", "120"]) == 0
        assert simulate(["--config", CONFIG, "--requests", str(request_file), "--algo", algo,
                         "--out", str(tmp_path / "sim.csv"),
                         "--errors", str(tmp_path / "sim.log")]) == 0
    assert (tmp_path / "live.csv").read_bytes() == (tmp_path / "sim.csv").read_bytes()
    assert (tmp_path / "live.log").read_bytes() == (tmp_path / "sim.log").read_bytes()
    assert png.stat().st_size > 10000


def test_no_server_is_reported_before_any_window(tmp_path, request_file, capsys):
    code = live(["--config", CONFIG, "--requests", str(request_file),
                 "--algo", "127.0.0.1:%d" % free_port(), "--out", str(tmp_path / "o.csv")])
    assert code == 1 and "cannot connect" in capsys.readouterr().err
    assert not (tmp_path / "o.csv").exists()


@pytest.mark.parametrize("args", [["--speed", "7"], ["--at", "3"], ["--algo", "nohost"]])
def test_bad_options_exit_2(request_file, args):
    base = ["--config", CONFIG, "--requests", str(request_file), "--algo", "127.0.0.1:1"]
    if args[0] == "--algo":
        base = base[:-2]
    with pytest.raises(SystemExit) as e:
        live(base + args)
    assert e.value.code == 2
