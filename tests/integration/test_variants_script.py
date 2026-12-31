"""scripts/smart_variants.py still runs and writes its tables (the numbers behind A2 and A3)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import experiments  # noqa: E402
import smart_variants  # noqa: E402
from elevator_core.allocation import SmartAllocator  # noqa: E402


def test_one_seed_writes_every_table(tmp_path, capsys):
    assert smart_variants.main(["--seeds", "1", "--out", str(tmp_path)]) == 0
    capsys.readouterr()
    text = (tmp_path / "smart-variants.md").read_text()
    rows = [line for line in text.splitlines() if line.startswith(("| example", "| resid", "| office"))]
    per_load = len(smart_variants.WEIGHTS) + len(smart_variants.FULL) + 2
    assert len(rows) == len(smart_variants.LOADS) * per_load


def test_the_weight_named_default_is_the_default():
    label = smart_variants.LABELS["weight"][smart_variants.DEFAULT]
    assert label == "%d (default)" % SmartAllocator().wait_scale


def test_seeds_are_not_those_of_the_experiments():
    seeds = range(smart_variants.FIRST_SEED, smart_variants.FIRST_SEED + 20)
    assert not set(seeds) & set(experiments.SEEDS)
