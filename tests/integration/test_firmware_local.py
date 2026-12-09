"""The firmware's server loop on the PC: a full run equals the PC algorithm (008 US1, SC-001)."""
import subprocess

import pytest

from contract_io import load_config
from elevator_core.allocation import ALGORITHMS
from firmware_fixtures import CONFIG, INTERPRETERS, command, running_firmware, wait_until
from generator import PATTERNS, RequestGenerator
from simulator.links import InProcessAlgorithmLink, TcpAlgorithmLink
from simulator.simulation import Simulation


def run(config, requests, link, folder, name):
    out, errors = folder / (name + ".csv"), folder / (name + ".log")
    try:
        result = Simulation(config, requests, link, out, errors).run()
    finally:
        link.close()
    return result, out.read_bytes()


@pytest.mark.parametrize("interpreter", INTERPRETERS)
def test_full_run_is_identical_to_the_pc(tmp_path, interpreter):
    config = load_config(CONFIG)
    requests = RequestGenerator(config, pattern=PATTERNS["up_peak"], duration_s=600).generate()
    _, expected = run(config, requests, InProcessAlgorithmLink(ALGORITHMS["smart"]()), tmp_path, "pc")
    with running_firmware(interpreter) as (port, log):
        result, got = run(config, requests, TcpAlgorithmLink("127.0.0.1", port), tmp_path, "fw")
        assert wait_until(lambda: any("closed:" in line for line in log))
    assert result.failed == 0 and result.aborted is None
    assert got == expected
    closed = [line for line in log if "closed:" in line]
    assert closed[0].endswith("%d requests, %d answered" % (result.requests, result.requests))


@pytest.mark.parametrize("interpreter", INTERPRETERS)
def test_runs_in_a_row_each_start_fresh(tmp_path, interpreter):
    config = load_config(CONFIG)
    requests = RequestGenerator(config, pattern=PATTERNS["lunch"], duration_s=300).generate()
    _, expected = run(config, requests, InProcessAlgorithmLink(ALGORITHMS["smart"]()), tmp_path, "pc")
    with running_firmware(interpreter) as (port, log):
        for n in range(2):
            _, got = run(config, requests, TcpAlgorithmLink("127.0.0.1", port), tmp_path, "fw%d" % n)
            assert got == expected
        assert wait_until(lambda: len([line for line in log if "closed:" in line]) == 2)


@pytest.mark.parametrize("interpreter", INTERPRETERS)
def test_other_algorithm_setting_is_used(tmp_path, interpreter):
    config = load_config(CONFIG)
    requests = RequestGenerator(config, pattern=PATTERNS["lunch"], duration_s=300).generate()
    _, expected = run(config, requests, InProcessAlgorithmLink(ALGORITHMS["nearest"]()), tmp_path, "pc")
    with running_firmware(interpreter, algo="nearest") as (port, log):
        assert log[0].startswith(interpreter if interpreter == "micropython" else "cpython")
        assert log[1].endswith("(nearest)")
        _, got = run(config, requests, TcpAlgorithmLink("127.0.0.1", port), tmp_path, "fw")
    assert got == expected


@pytest.mark.parametrize("interpreter", INTERPRETERS)
def test_bad_option_exits_with_2(interpreter):
    done = subprocess.run(command(interpreter, "--port", "x"), capture_output=True, text=True,
                          timeout=10)
    assert done.returncode == 2
    assert "bad port" in done.stdout
