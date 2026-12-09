"""tests/hardware/run_checks.py against the firmware running on the PC (008 US2, SC-002)."""
import os
import sys

import pytest

from firmware_fixtures import INTERPRETERS, ROOT, free_port, running_firmware

sys.path.insert(0, os.path.join(ROOT, "tests", "hardware"))
import run_checks  # noqa: E402

SHORT = ["--duration", "120", "--long-duration", "300"]


@pytest.mark.parametrize("interpreter", INTERPRETERS)
def test_every_check_passes_against_the_firmware(tmp_path, capsys, interpreter):
    with running_firmware(interpreter) as (port, _):
        code = run_checks.main(["--host", "127.0.0.1", "--port", str(port),
                                "--reports", str(tmp_path)] + SHORT)
    out = capsys.readouterr().out
    assert code == 0, out
    marks = [line[:4] for line in out.splitlines() if line[:1] in "✓✗-"]
    assert marks == ["✓ 3 ", "✓ 4 ", "✓ 5 ", "✓ 8 "], out
    assert "skipped" in out  # nearest and non-default vectors are not the board's algorithm
    reports = list(tmp_path.glob("report-*.md"))
    assert len(reports) == 1
    text = reports[0].read_text()
    assert "127.0.0.1:%d" % port in text and "| ✓ | ✓ |" in text


def test_skip_long_reports_check_8_as_skipped(tmp_path, capsys):
    with running_firmware("cpython") as (port, _):
        code = run_checks.main(["--host", "127.0.0.1", "--port", str(port), "--skip-long",
                                "--reports", str(tmp_path)] + SHORT)
    out = capsys.readouterr().out
    assert code == 0
    assert "- 8 Long run: skipped" in out


def test_unreachable_address_is_one_line_and_exit_1(tmp_path, capsys):
    code = run_checks.main(["--host", "127.0.0.1", "--port", str(free_port()),
                            "--reports", str(tmp_path)] + SHORT)
    captured = capsys.readouterr()
    assert code == 1
    assert captured.err.startswith("run_checks: cannot connect to 127.0.0.1:")
    assert len(captured.err.strip().splitlines()) == 1
    assert not list(tmp_path.glob("report-*.md"))


def test_a_board_with_another_algorithm_fails_check_4(tmp_path, capsys):
    with running_firmware("cpython", algo="nearest") as (port, _):
        code = run_checks.main(["--host", "127.0.0.1", "--port", str(port), "--skip-long",
                                "--reports", str(tmp_path)] + SHORT)
    out = capsys.readouterr().out
    assert code == 1
    assert "✗ 4 Full run identical to PC" in out
    assert "✗ 3 Vectors over WiFi" in out
