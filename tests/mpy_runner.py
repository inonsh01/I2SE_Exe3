"""Run the shared-core tests without pytest (works on MicroPython and CPython).

Usage (from the repository root):
    micropython tests/mpy_runner.py
"""
import sys

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit/core")
sys.path.insert(0, "tests/unit/firmware")
sys.path.insert(0, "firmware/esp32")

MODULES = [
    "test_floors",
    "test_spec",
    "test_motion",
    "test_look_queue",
    "test_protocol",
    "test_elevator_model",
    "test_nearest",
    "test_nearest_direction",
    "test_smart_learn",
    "test_timeline",
    "test_cost",
    "test_smart",
    "test_fw_server",
]


def main():
    passed = 0
    failed = 0
    for name in MODULES:
        try:
            module = __import__(name)
        except Exception as e:  # noqa: BLE001 - an import error (e.g. unsupported module) is a failure
            failed += 1
            print("FAIL " + name + " (import): " + repr(e))
            continue
        for attr in sorted(dir(module)):
            if not attr.startswith("test_"):
                continue
            fn = getattr(module, attr)
            if not callable(fn):
                continue
            try:
                fn()
                passed += 1
                print("PASS " + name + "." + attr)
            except Exception as e:  # noqa: BLE001 - report every failure
                failed += 1
                print("FAIL " + name + "." + attr + ": " + repr(e))
    print(str(passed) + " passed, " + str(failed) + " failed")
    sys.exit(1 if failed else 0)


main()
