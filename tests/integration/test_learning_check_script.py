"""scripts/learning_check.py still runs, and its control really learns nothing (D26)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import learning_check  # noqa: E402
from contract_io import load_config  # noqa: E402


def test_one_seed_writes_every_load(tmp_path, capsys):
    assert learning_check.main(["--seeds", "1", "--out", str(tmp_path)]) == 0
    capsys.readouterr()
    text = (tmp_path / "learning-check.md").read_text()
    rows = [line for line in text.splitlines() if line.startswith(("| example", "| resid", "| office"))]
    assert len(rows) == len(learning_check.LOADS)


def test_control_shares_do_not_depend_on_the_requests():
    allocator = learning_check.VARIANTS["control"]()
    allocator.on_config(load_config(learning_check.PATHS["residential"]))
    before = allocator.demand.shares(0.0)
    allocator.demand.add(1.0, 0)
    assert allocator.demand.shares(2.0) == before
    assert set(before.values()) == {1 / 9}  # floors 0-8


def test_changing_day_runs_the_patterns_in_order():
    config = load_config(learning_check.PATHS["residential"])
    requests = learning_check.requests_for(config, learning_check.CHANGING, 6)
    times = [r["time_s"] for r in requests]
    assert times == sorted(times) and 1200 < times[-1] <= 1800
    assert len({r["request_id"] for r in requests}) == len(requests)
    morning = [r["src"] for r in requests if r["time_s"] < 600]
    evening = [r["dst"] for r in requests if r["time_s"] >= 1200]
    assert morning.count(0) > len(morning) / 2 and evening.count(0) > len(evening) / 2
