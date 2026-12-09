"""Algorithm failures never break a run; the abort rule stops broken runs (005 US3, D10)."""
import csv
import time

from contract_io import read_output
from elevator_core.allocation import SmartAllocator
from sim_fixtures import example
from simulator.links import InProcessAlgorithmLink
from simulator.simulation import Simulation


def requests(n, gap=30.0):
    return [{"request_id": "R%d" % i, "time_s": round(i * gap, 3), "src": 0, "dst": 5 + i % 10}
            for i in range(1, n + 1)]


class ScriptedLink(InProcessAlgorithmLink):
    """A smart algorithm whose reply is replaced for requests chosen by `bad(n)` (n from 1)."""

    def __init__(self, bad, mode="unknown", delay=0.0):
        InProcessAlgorithmLink.__init__(self, SmartAllocator())
        self.bad, self.mode, self.delay, self.n = bad, mode, delay, 0

    def request(self, request):
        self.n += 1
        if self.delay:
            time.sleep(self.delay)
        reply = InProcessAlgorithmLink.request(self, request)
        if not self.bad(self.n):
            return reply
        if self.mode == "timeout":
            self.last_error = "timeout: no response within 5 s"
            return None
        if self.mode == "unknown":
            return {"request_id": request["request_id"], "elevator_id": "E9"}
        return {"request_id": request["request_id"], "elevator_id": "E2"}  # E2 misses floor 5-9


def run(tmp_path, link, reqs, name="run"):
    out, err = tmp_path / (name + ".csv"), tmp_path / (name + ".log")
    result = Simulation(example(), reqs, link, out, err).run()
    with open(err, newline="") as f:
        errors = list(csv.reader(f))
    return result, read_output(out), errors


def test_unknown_elevator_is_logged_and_run_continues(tmp_path):
    result, rows, errors = run(tmp_path, ScriptedLink(lambda n: n == 2), requests(5))
    assert errors[0] == ["request_id", "time_s", "reason"]
    assert [e[:2] for e in errors[1:]] == [["R2", "60.000"]]
    assert "unknown elevator 'E9'" in errors[1][2] and "rule 8" in errors[1][2]
    assert "R2" not in {r["request_id"] for r in rows}
    assert {r["request_id"] for r in rows if r["event"] == "DROPOFF"} == {"R1", "R3", "R4", "R5"}
    assert (result.failed, result.aborted) == (1, None)


def test_elevator_not_serving_both_floors_is_invalid(tmp_path):
    result, rows, errors = run(tmp_path, ScriptedLink(lambda n: n == 1, "wrong"), requests(3))
    assert errors[1][0] == "R1" and "does not serve" in errors[1][2]


def test_timeout_is_logged(tmp_path):
    result, rows, errors = run(tmp_path, ScriptedLink(lambda n: n == 3, "timeout"), requests(4))
    assert errors[1][0] == "R3" and errors[1][2].startswith("timeout")
    assert result.failed == 1


def test_ten_consecutive_failures_abort_and_keep_rows(tmp_path):
    result, rows, errors = run(tmp_path, ScriptedLink(lambda n: n > 3), requests(30))
    assert "10 consecutive" in result.aborted
    assert result.requests == 13 and len(errors) == 11
    assert {r["request_id"] for r in rows if r["event"] == "ASSIGN"} == {"R1", "R2", "R3"}


def test_more_than_half_failed_after_20_requests_aborts(tmp_path):
    pattern = lambda n: n % 5 in (3, 4, 0)   # 2 good, 3 bad, repeated  # noqa: E731
    result, rows, errors = run(tmp_path, ScriptedLink(pattern), requests(40))
    assert "more than 50%" in result.aborted
    assert result.requests == 20 and result.failed == 12


def test_nine_failures_then_a_success_do_not_abort(tmp_path):
    result, rows, errors = run(tmp_path, ScriptedLink(lambda n: 2 <= n <= 10), requests(25))
    assert result.aborted is None and result.failed == 9


def test_waiting_for_the_algorithm_does_not_move_the_clock(tmp_path):
    reqs = requests(6, gap=5.0)
    _, fast, _ = run(tmp_path, ScriptedLink(lambda n: False), reqs, "fast")
    _, slow, _ = run(tmp_path, ScriptedLink(lambda n: False, delay=0.05), reqs, "slow")
    assert fast == slow
