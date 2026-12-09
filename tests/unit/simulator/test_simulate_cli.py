"""The `simulate` command (005 US4, contracts/cli.md)."""
import copy
import json
import socket
import subprocess
import sys

import pytest

from elevator_core.allocation import SmartAllocator
from sim_fixtures import EXAMPLE, REPO
from simulator.cli import main

sys.path.insert(0, str(REPO / "tests" / "integration"))
from server_fixtures import running_server  # noqa: E402

REQUESTS = REPO / "tests" / "fixtures" / "requests" / "valid.csv"
CONFIG = REPO / "contracts" / "example.config.json"


def run(argv):
    try:
        return main(argv)
    except SystemExit as e:
        return e.code


def closed_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_full_run(tmp_path, capsys):
    out, err = tmp_path / "o.csv", tmp_path / "e.log"
    with running_server(SmartAllocator) as server:
        code = run(["--config", str(CONFIG), "--requests", str(REQUESTS),
                    "--algo", "127.0.0.1:%d" % server.address[1], "--out", str(out),
                    "--errors", str(err)])
    assert code == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 3
    assert lines[0].startswith("simulated 4 requests (0 retries), 0 failed")
    assert lines[2] == "wrote %s and %s" % (out, err)
    assert len(out.read_text().splitlines()) == 1 + 3 * 4


def test_default_output_names(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with running_server(SmartAllocator) as server:
        assert run(["--config", str(CONFIG), "--requests", str(REQUESTS),
                    "--algo", "127.0.0.1:%d" % server.address[1]]) == 0
    assert (tmp_path / "output.csv").exists() and (tmp_path / "errors.log").exists()


def test_invalid_config_fails_before_connecting(tmp_path, capsys):
    bad = copy.deepcopy(EXAMPLE)
    bad["building"]["elevators"][1]["id"] = "E1"
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad))
    out = tmp_path / "o.csv"
    code = run(["--config", str(path), "--requests", str(REQUESTS),
                "--algo", "127.0.0.1:%d" % closed_port(), "--out", str(out)])
    assert code == 2 and "contract §13 rule 1" in capsys.readouterr().err
    assert not out.exists()


def test_invalid_requests_and_address(tmp_path, capsys):
    bad = REPO / "tests" / "fixtures" / "requests" / "unsorted.csv"
    assert run(["--config", str(CONFIG), "--requests", str(bad), "--algo", "x:1"]) == 2
    assert run(["--config", str(CONFIG), "--requests", str(REQUESTS), "--algo", "nope"]) == 2
    assert "--algo" in capsys.readouterr().err


def test_cannot_connect(tmp_path, capsys):
    code = run(["--config", str(CONFIG), "--requests", str(REQUESTS),
                "--algo", "127.0.0.1:%d" % closed_port(), "--out", str(tmp_path / "o.csv"),
                "--errors", str(tmp_path / "e.log")])
    assert code == 1 and "cannot connect to 127.0.0.1" in capsys.readouterr().err


def test_aborted_run_exits_1(tmp_path, capsys):
    class Wrong(SmartAllocator):
        def on_request(self, request):
            return "E9"

    reqs = tmp_path / "r.csv"
    reqs.write_text("request_id,time_s,src,dst\n" + "".join(
        "R%d,%d.000,0,7\n" % (i, i) for i in range(1, 16)))
    with running_server(Wrong) as server:
        code = run(["--config", str(CONFIG), "--requests", str(reqs),
                    "--algo", "127.0.0.1:%d" % server.address[1],
                    "--out", str(tmp_path / "o.csv"), "--errors", str(tmp_path / "e.log")])
    assert code == 1 and "run aborted: 10 consecutive" in capsys.readouterr().err


def test_python_dash_m_help():
    result = subprocess.run([sys.executable, "-m", "simulator", "--help"],
                            capture_output=True, text=True)
    assert result.returncode == 0 and "--algo" in result.stdout
