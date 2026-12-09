"""The whole pipeline through the command-line tools (006 US4, testing strategy §2.4):
generate -> algo-server -> simulate -> check-run -> analyze, for both algorithms.
"""
import re
import signal
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONFIG = str(REPO / "contracts" / "example.config.json")


def tool(module, *args, cwd):
    return subprocess.run([sys.executable, "-m", module, *args], cwd=cwd, capture_output=True,
                          text=True, timeout=120)


def start_server(algo):
    proc = subprocess.Popen([sys.executable, "-u", "-m", "algo_server", "--host", "127.0.0.1",
                             "--port", "0", "--algo", algo], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    first = proc.stdout.readline().strip()
    match = re.fullmatch(r"listening on 127\.0\.0\.1:(\d+) \(%s\)" % algo, first)
    assert match, first
    return proc, match.group(1)


def test_full_pipeline(tmp_path):
    gen = tool("generator", "--config", CONFIG, "--duration", "300", "--out", "requests.csv",
               cwd=tmp_path)
    assert gen.returncode == 0, gen.stderr

    for algo in ("smart", "nearest"):
        proc, port = start_server(algo)
        try:
            sim = tool("simulator", "--config", CONFIG, "--requests", "requests.csv",
                       "--algo", "127.0.0.1:" + port, "--out", algo + ".csv",
                       "--errors", algo + ".log", cwd=tmp_path)
        finally:
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=10)
        assert sim.returncode == 0, sim.stderr
        check = subprocess.run([sys.executable, "-c",
                                "import sys; from analysis.check_cli import main; sys.exit(main())",
                                "--config", CONFIG, "--requests", "requests.csv",
                                "--output", algo + ".csv", "--errors", algo + ".log"],
                               cwd=tmp_path, capture_output=True, text=True, timeout=120)
        assert check.returncode == 0, check.stdout
        assert check.stdout.splitlines()[-1] == "all checked rules pass"

    analyze = tool("analysis", "--config", CONFIG, "--output", "smart.csv", "--errors", "smart.log",
                   "--compare", "nearest.csv", "--compare-errors", "nearest.log",
                   "--charts", "charts", cwd=tmp_path)
    assert analyze.returncode == 0, analyze.stderr
    lines = analyze.stdout.splitlines()
    assert lines[0].split() == ["metric", "smart", "nearest", "change"]
    assert sorted(p.name for p in (tmp_path / "charts").iterdir()) == [
        "compare.png", "nearest-wait.png", "smart-wait.png"]
