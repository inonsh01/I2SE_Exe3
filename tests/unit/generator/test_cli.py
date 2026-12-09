"""The `generate` command (US4, FR-014, FR-015, contracts/cli.md)."""
import copy
import json
import subprocess
import sys

from contract_io import read_requests
from gen_fixtures import EXAMPLE, EXAMPLE_PATH
from generator.cli import main


def run(argv):
    """Call main and return its exit code, including argparse's SystemExit."""
    try:
        return main(argv)
    except SystemExit as e:
        return e.code


def test_valid_run_writes_file_and_prints_summary(tmp_path, capsys):
    out = tmp_path / "reqs.csv"
    assert run(["--config", str(EXAMPLE_PATH), "--duration", "600", "--out", str(out)]) == 0
    requests = read_requests(out, EXAMPLE)
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 1
    assert lines[0] == (f"wrote {len(requests)} requests to {out} "
                        f"(pattern up_peak, 21.6/min, 600 s, seed 42)")


def test_two_runs_are_byte_identical(tmp_path):
    for name in ("a.csv", "b.csv"):
        assert run(["--config", str(EXAMPLE_PATH), "--out", str(tmp_path / name)]) == 0
    assert (tmp_path / "a.csv").read_bytes() == (tmp_path / "b.csv").read_bytes()


def test_explicit_pattern_and_rate(tmp_path, capsys):
    out = tmp_path / "l.csv"
    argv = ["--config", str(EXAMPLE_PATH), "--pattern", "lunch", "--rate", "6",
            "--duration", "300", "--out", str(out)]
    assert run(argv) == 0
    assert "(pattern lunch, 6/min, 300 s, seed 42)" in capsys.readouterr().out


def check_bad_option(tmp_path, capsys, extra, option):
    out = tmp_path / "bad.csv"
    assert run(["--config", str(EXAMPLE_PATH), "--out", str(out)] + extra) == 2
    err = capsys.readouterr().err
    assert "generate: error:" in err and option in err
    assert not out.exists()


def test_unknown_pattern(tmp_path, capsys):
    check_bad_option(tmp_path, capsys, ["--pattern", "nope"], "--pattern")


def test_negative_duration(tmp_path, capsys):
    check_bad_option(tmp_path, capsys, ["--duration", "-1"], "--duration")


def test_zero_rate(tmp_path, capsys):
    check_bad_option(tmp_path, capsys, ["--rate", "0"], "--rate")


def test_invalid_config(tmp_path, capsys):
    bad = copy.deepcopy(EXAMPLE)
    bad["building"]["elevators"][1]["id"] = "E1"  # duplicate id, rule 1
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad))
    out = tmp_path / "r.csv"
    assert run(["--config", str(path), "--out", str(out)]) == 2
    err = capsys.readouterr().err
    assert "generate: error:" in err and "contract §13 rule 1" in err
    assert not out.exists()


def test_missing_config_file(tmp_path, capsys):
    out = tmp_path / "r.csv"
    assert run(["--config", str(tmp_path / "nope.json"), "--out", str(out)]) == 2
    assert "generate: error:" in capsys.readouterr().err
    assert not out.exists()


def test_default_out_is_requests_csv_in_current_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert run(["--config", str(EXAMPLE_PATH), "--duration", "60"]) == 0
    assert (tmp_path / "requests.csv").exists()


def test_python_dash_m_help():
    result = subprocess.run([sys.executable, "-m", "generator", "--help"],
                            capture_output=True, text=True)
    assert result.returncode == 0
    assert "--config" in result.stdout
