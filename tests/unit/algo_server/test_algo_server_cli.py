"""The `algo-server` command (004 US4, contracts/cli.md)."""
import json
import re
import signal
import socket
import subprocess
import sys
from pathlib import Path

from algo_server.cli import main

REPO = Path(__file__).resolve().parents[3]


def run(argv):
    try:
        return main(argv)
    except SystemExit as e:
        return e.code


def test_switch_with_nearest_is_rejected(capsys):
    assert run(["--algo", "nearest", "--no-priority"]) == 2
    assert "smart" in capsys.readouterr().err


def test_unknown_algorithm_is_rejected(capsys):
    assert run(["--algo", "best"]) == 2
    assert "--algo" in capsys.readouterr().err


def test_busy_port(capsys):
    holder = socket.socket()
    holder.bind(("127.0.0.1", 0))
    holder.listen(1)
    port = holder.getsockname()[1]
    try:
        assert run(["--host", "127.0.0.1", "--port", str(port)]) == 1
    finally:
        holder.close()
    assert "algo-server: error: cannot listen on 127.0.0.1:%d" % port in capsys.readouterr().err


def test_help():
    assert run(["--help"]) == 0


def test_subprocess_serves_and_stops_on_ctrl_c():
    proc = subprocess.Popen([sys.executable, "-u", "-m", "algo_server", "--host", "127.0.0.1",
                             "--port", "0"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True)
    try:
        first = proc.stdout.readline().strip()
        match = re.fullmatch(r"listening on 127\.0\.0\.1:(\d+) \(smart\)", first)
        assert match, first
        config = (REPO / "contracts" / "example.config.json").read_text()
        request = {"request_id": "R1", "time_s": 3.1, "src": 0, "dst": 7}
        with socket.create_connection(("127.0.0.1", int(match.group(1))), timeout=5) as conn:
            conn.sendall((json.dumps(json.loads(config)) + "\n" + json.dumps(request) + "\n").encode())
            reply = json.loads(conn.makefile().readline())
        assert reply["request_id"] == "R1"
        proc.send_signal(signal.SIGINT)
        out, err = proc.communicate(timeout=5)
    finally:
        if proc.poll() is None:
            proc.kill()
    assert proc.returncode == 0, err
    assert out.strip().splitlines()[-1] == "stopped"
