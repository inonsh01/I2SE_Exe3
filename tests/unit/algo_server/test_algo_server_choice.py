"""Algorithm choice for the server (004 US3, research R3)."""
import pytest

from algo_server import make_allocator
from algo_server.server import describe
from elevator_core.allocation import NearestAllocator, SmartAllocator


def test_default_is_smart_with_everything_on():
    a = make_allocator()
    assert isinstance(a, SmartAllocator)
    assert a.use_priority and a.use_capacity


def test_new_object_each_call():
    assert make_allocator() is not make_allocator()


def test_nearest():
    assert isinstance(make_allocator("nearest"), NearestAllocator)


def test_smart_switches():
    assert make_allocator("smart", use_priority=False).use_priority is False
    assert make_allocator("smart", use_capacity=False).use_capacity is False


def test_switches_with_nearest_are_rejected():
    with pytest.raises(ValueError, match="smart"):
        make_allocator("nearest", use_priority=False)
    with pytest.raises(ValueError, match="smart"):
        make_allocator("nearest", use_capacity=False)


def test_unknown_algorithm_is_rejected():
    with pytest.raises(ValueError, match="best"):
        make_allocator("best")


def test_describe():
    assert describe("smart", True, True) == "smart"
    assert describe("smart", False, True) == "smart, no priority"
    assert describe("smart", True, False) == "smart, no capacity"
    assert describe("smart", False, False) == "smart, no priority, no capacity"
    assert describe("nearest", True, True) == "nearest"


def test_learn_weight_is_off_by_default_and_passed_to_smart():
    assert make_allocator().learn_weight == 0
    assert make_allocator("smart", learn_weight=0.5).learn_weight == 0.5
    assert describe("smart", True, True, 0.5) == "smart, learn 0.5"


def test_learn_weight_is_rejected_for_baselines_and_when_negative():
    with pytest.raises(ValueError, match="smart"):
        make_allocator("nearest", learn_weight=0.5)
    with pytest.raises(ValueError, match="0 or more"):
        make_allocator("smart", learn_weight=-1)
