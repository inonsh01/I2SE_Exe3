"""The `check-run` command (006 US3, contracts/cli.md)."""
import json
import subprocess
import sys

from analysis.check_cli import main
from analysis_fixtures import CONFIG_PATH, EXAMPLE, GOLDEN, write_errors, write_output


def run(argv):
    try:
        return main(argv)
    except SystemExit as e:
        return e.code


def files(tmp_path, rows):
    req = tmp_path / "r.csv"
    req.write_text("request_id,time_s,src,dst\nR1,3.100,0,7\n")
    return ["--config", str(CONFIG_PATH), "--requests", str(req),
            "--output", str(write_output(tmp_path / "o.csv", rows)),
            "--errors", str(write_errors(tmp_path / "e.log", []))]


def test_all_pass(tmp_path, capsys):
    assert run(files(tmp_path, GOLDEN)) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "PASS  1 no lost passenger"
    assert lines[7] == "--    8 reproducible (not checked: needs two runs)"
    assert lines[8] == "PASS  9 format"
    assert lines[-1] == "all checked rules pass"


def test_failures_exit_1_with_examples(tmp_path, capsys):
    assert run(files(tmp_path, GOLDEN[:2])) == 1
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "FAIL  1 no lost passenger (1)"
    assert out[1] == "        R1: picked up, never dropped off"
    assert out[-1] == "1 rule failed"


def test_unreadable_output(tmp_path, capsys):
    argv = files(tmp_path, GOLDEN)
    (tmp_path / "o.csv").write_text("bad header\n")
    assert run(argv) == 1
    out = capsys.readouterr().out
    assert "--    1 no lost passenger (not checked: output.csv unreadable)" in out
    assert "FAIL  9 format (1)" in out


def test_warnings_are_printed(tmp_path, capsys):
    assert run(files(tmp_path, GOLDEN + [("X1", 30.0, 0, 5, "E1", "ASSIGN", 0)])) == 0
    assert "warning: 1 rows of unknown passengers (X1)" in capsys.readouterr().out


def test_invalid_inputs_exit_2(tmp_path, capsys):
    argv = files(tmp_path, GOLDEN)
    bad = tmp_path / "bad.json"
    config = json.loads(json.dumps(EXAMPLE))
    config["building"]["elevators"][1]["id"] = "E1"
    bad.write_text(json.dumps(config))
    assert run(["--config", str(bad)] + argv[2:]) == 2
    (tmp_path / "r.csv").write_text("request_id,time_s,src,dst\nR1,3.100,0,0\n")
    assert run(argv) == 2
    assert "check-run: error" in capsys.readouterr().err


def test_console_script_help():
    result = subprocess.run([sys.executable, "-c", "from analysis.check_cli import main; main()",
                             "--help"], capture_output=True, text=True)
    assert result.returncode == 0 and "--requests" in result.stdout
