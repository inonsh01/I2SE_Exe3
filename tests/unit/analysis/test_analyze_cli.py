"""The `analyze` command (006 US1, US2; contracts/cli.md)."""
import subprocess
import sys

from analysis.cli import main
from analysis_fixtures import CONFIG_PATH, GOLDEN, trip, write_errors, write_output


def run(argv):
    try:
        return main(argv)
    except SystemExit as e:
        return e.code


def test_one_run(tmp_path, capsys):
    out = write_output(tmp_path / "smart.csv", GOLDEN)
    log = write_errors(tmp_path / "smart.log", [])
    assert run(["--config", str(CONFIG_PATH), "--output", str(out), "--errors", str(log)]) == 0
    text = capsys.readouterr().out
    assert text.splitlines()[0] == "run: smart (1 passengers)"
    assert "19.117" in text and "failed 0" in text


def test_bad_files_exit_2(tmp_path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text("nope\n")
    assert run(["--config", str(CONFIG_PATH), "--output", str(bad)]) == 2
    assert run(["--config", str(CONFIG_PATH), "--output", str(tmp_path / "missing.csv")]) == 2
    out = write_output(tmp_path / "o.csv", GOLDEN)
    badlog = tmp_path / "e.log"
    badlog.write_text("x\n")
    assert run(["--config", str(CONFIG_PATH), "--output", str(out), "--errors", str(badlog)]) == 2
    assert "analyze: error" in capsys.readouterr().err


def test_python_dash_m_help():
    result = subprocess.run([sys.executable, "-m", "analysis", "--help"],
                            capture_output=True, text=True)
    assert result.returncode == 0 and "--compare" in result.stdout
