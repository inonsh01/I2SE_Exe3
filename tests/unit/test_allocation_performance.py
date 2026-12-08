"""SC-005: one decision with 4 elevators x 20 passengers in under 50 ms (best of 3)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "core"))

from alloc_fixtures import config, elevator, request  # noqa: E402
from elevator_core.allocation import SmartAllocator  # noqa: E402


def loaded_allocator():
    smart = SmartAllocator()
    smart.on_config(config([elevator("E" + str(i)) for i in range(1, 5)]))
    n = 0
    for model in smart.models:
        for k in range(20):
            n += 1
            src = k % 20
            model.commit(request("P" + str(n), 0.0, src, (src + 7) % 21))
    return smart


def test_one_decision_is_fast():
    best = None
    for _ in range(3):
        smart = loaded_allocator()
        start = time.perf_counter()
        smart.on_request(request("NEW", 1.0, 3, 17))
        elapsed = time.perf_counter() - start
        best = elapsed if best is None else min(best, elapsed)
    assert best < 0.050, best
