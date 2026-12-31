"""scripts/experiments.py still runs and writes its outputs (the numbers behind docs/conclusions.md)."""
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import experiments  # noqa: E402


def test_one_seed_writes_tables_csv_and_charts(tmp_path, capsys):
    assert experiments.main(["--seeds", "1", "--out", str(tmp_path)]) == 0
    capsys.readouterr()
    text = (tmp_path / "experiments.md").read_text()
    for heading in ("## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6.", "## 7.", "## 8."):
        assert heading in text
    rows = list(csv.DictReader(open(tmp_path / "experiments.csv")))
    assert len(rows) == 189  # unique cells of sections 1-8 (shared cells run once), one seed each
    assert all(int(r["delivered"]) == int(r["passengers"]) for r in rows)  # nobody lost
    assert all(r["aborted"] == "False" for r in rows)
    assert (tmp_path / "patterns.png").stat().st_size > 10_000
    assert (tmp_path / "load.png").stat().st_size > 10_000
