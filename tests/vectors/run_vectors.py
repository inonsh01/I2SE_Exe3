"""Run every shared vector (MicroPython and CPython).

Usage (from the repository root):
    micropython tests/vectors/run_vectors.py
"""
import os
import sys

sys.path.insert(0, "src")
sys.path.insert(0, "tests/vectors")

from vector_runner import load_vector, run_vector  # noqa: E402

VECTOR_DIR = "tests/vectors"


def main():
    names = sorted(n for n in os.listdir(VECTOR_DIR) if n.endswith(".json"))
    if not names:
        print("FAIL no vectors found in " + VECTOR_DIR)
        sys.exit(1)
    failed = 0
    for name in names:
        vector = load_vector(VECTOR_DIR + "/" + name)
        mismatches = run_vector(vector)
        if mismatches:
            failed += 1
            print("FAIL " + vector["name"] + ": " + "; ".join(mismatches))
        else:
            print("PASS " + vector["name"])
    print(str(len(names) - failed) + " passed, " + str(failed) + " failed")
    sys.exit(1 if failed else 0)


main()
