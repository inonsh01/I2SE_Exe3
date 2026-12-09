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


def test_compare_and_charts(tmp_path, capsys):
    a = write_output(tmp_path / "smart.csv", trip("R1", 0, 5, 0.0, 2.0, 12.0))
    b = write_output(tmp_path / "nearest.csv", trip("R1", 0, 5, 0.0, 4.0, 14.0))
    la, lb = write_errors(tmp_path / "a.log", []), write_errors(tmp_path / "b.log", [])
    charts = tmp_path / "charts"
    assert run(["--config", str(CONFIG_PATH), "--output", str(a), "--errors", str(la),
                "--compare", str(b), "--compare-errors", str(lb), "--charts", str(charts)]) == 0
    text = capsys.readouterr().out
    assert text.splitlines()[0].split() == ["metric", "smart", "nearest", "change"]
    assert "warning" not in text
    for name in ("smart-wait.png", "nearest-wait.png", "compare.png"):
        assert (charts / name).exists() and ("wrote %s" % (charts / name)) in text


def test_compare_warns_on_different_passengers(tmp_path, capsys):
    a = write_output(tmp_path / "a.csv", GOLDEN)
    b = write_output(tmp_path / "b.csv", trip("R9", 0, 5, 0.0, 4.0, 14.0))
    assert run(["--config", str(CONFIG_PATH), "--output", str(a), "--compare", str(b)]) == 0
    assert capsys.readouterr().out.startswith("warning: the runs do not contain the same passengers")


def test_compare_errors_needs_compare(tmp_path):
    a = write_output(tmp_path / "a.csv", GOLDEN)
    assert run(["--config", str(CONFIG_PATH), "--output", str(a), "--compare-errors", str(a)]) == 2


def test_charts_for_one_run(tmp_path, capsys):
    a = write_output(tmp_path / "a.csv", GOLDEN)
    assert run(["--config", str(CONFIG_PATH), "--output", str(a), "--charts", str(tmp_path)]) == 0
    assert (tmp_path / "a-wait.png").exists() and not (tmp_path / "compare.png").exists()
