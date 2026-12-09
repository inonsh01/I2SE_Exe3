"""Metrics of one run (006 US1, D21) and comparison (US2)."""
import pytest

from analysis.metrics import Metrics, Stat, format_metrics
from analysis.run import RunData
from analysis_fixtures import CONFIG_PATH, GOLDEN, trip, write_errors, write_output


def load(tmp_path, rows, errors=None, name="o"):
    out = write_output(tmp_path / (name + ".csv"), sorted(rows, key=lambda r: r[1]))
    log = write_errors(tmp_path / (name + ".log"), errors) if errors is not None else None
    return RunData.load(CONFIG_PATH, out, log)


def test_stat_nearest_rank():
    s = Stat.of(list(range(1, 21)))           # 1..20
    assert (s.avg, s.p95, s.max) == (10.5, 19, 20)
    assert Stat.of([4.0]).p95 == 4.0
    assert Stat.of(list(range(1, 101))).p95 == 95
    assert Stat.of([]) is None


def test_golden_metrics(tmp_path):
    m = Metrics.compute(load(tmp_path, GOLDEN, []))
    assert (m.passengers, m.delivered, m.undelivered, m.full_arrivals, m.failed) == (1, 1, 0, 0, 0)
    assert m.total.avg == pytest.approx(19.117)
    assert m.waiting.avg == pytest.approx(2.0)
    assert m.travel.avg == pytest.approx(17.117)
    assert m.total.max == pytest.approx(19.117) and m.total.p95 == pytest.approx(19.117)


def test_retry_chain_counts_once_with_lost_wait(tmp_path):
    rows = trip("R5", 0, 9, 10.0) + trip("R5-2", 0, 9, 16.5, 40.0, 70.0, elevator="E2")
    m = Metrics.compute(load(tmp_path, rows, []))
    assert (m.passengers, m.delivered, m.full_arrivals) == (1, 1, 1)
    assert m.total.avg == pytest.approx(60.0)
    assert m.waiting.avg == pytest.approx(30.0)
    assert m.travel.avg == pytest.approx(30.0)


def test_undelivered_are_left_out_of_times(tmp_path):
    rows = trip("R1", 0, 5, 1.0) + trip("R2", 0, 6, 2.0, 4.0, 14.0)
    m = Metrics.compute(load(tmp_path, rows, [("R1-2", 5.5, "timeout"), ("R3", 7.0, "invalid")]))
    assert (m.passengers, m.delivered, m.undelivered, m.full_arrivals, m.failed) == (3, 1, 2, 1, 2)
    assert m.total.avg == pytest.approx(12.0) and m.total.max == pytest.approx(12.0)


def test_failed_is_unknown_without_log(tmp_path):
    m = Metrics.compute(load(tmp_path, GOLDEN))
    assert m.failed is None
    assert "failed unknown" in format_metrics(m, "o")


def test_empty_run(tmp_path):
    m = Metrics.compute(load(tmp_path, [], []))
    assert (m.passengers, m.delivered, m.total, m.waiting, m.travel) == (0, 0, None, None, None)
    assert "no delivered passengers" in format_metrics(m, "o")


def test_format_metrics(tmp_path):
    text = format_metrics(Metrics.compute(load(tmp_path, GOLDEN, [])), "o")
    lines = text.splitlines()
    assert lines[0] == "run: o (1 passengers)"
    assert lines[1] == "delivered 1, undelivered 0, full arrivals 0, failed 0"
    assert lines[2].split() == ["metric", "avg", "p95", "max"]
    assert lines[3].split() == ["total", "time", "19.117", "19.117", "19.117"]
    assert lines[4].split() == ["waiting", "2.000", "2.000", "2.000"]
    assert lines[5].split() == ["travel", "17.117", "17.117", "17.117"]
