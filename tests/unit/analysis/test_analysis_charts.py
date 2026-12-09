"""Charts saved as PNG images (006 US2, D16, research R3)."""
from analysis.charts import compare_bars, wait_histogram
from analysis.run import RunData
from analysis_fixtures import CONFIG_PATH, GOLDEN, trip, write_output

PNG = b"\x89PNG\r\n\x1a\n"


def run(tmp_path, rows, name):
    return RunData.load(CONFIG_PATH, write_output(tmp_path / (name + ".csv"), rows))


def test_wait_histogram_and_compare_bars(tmp_path):
    rows = []
    for i in range(40):
        rows += trip("R%d" % i, 0, 5, float(i), i + 2.0 + i % 7, i + 20.0 + i % 7)
    smart = run(tmp_path, sorted(rows, key=lambda r: r[1]), "smart")
    other = run(tmp_path, GOLDEN, "nearest")
    path = wait_histogram(smart, tmp_path / "charts" / "smart-wait.png")
    assert path.read_bytes()[:8] == PNG and path.stat().st_size > 5000
    path = compare_bars({"smart": smart, "nearest": other}, tmp_path / "charts" / "compare.png")
    assert path.read_bytes()[:8] == PNG and path.stat().st_size > 5000


def test_charts_of_a_run_without_deliveries(tmp_path):
    empty = run(tmp_path, [], "empty")
    assert wait_histogram(empty, tmp_path / "w.png").read_bytes()[:8] == PNG
    assert compare_bars({"empty": empty}, tmp_path / "c.png").read_bytes()[:8] == PNG
