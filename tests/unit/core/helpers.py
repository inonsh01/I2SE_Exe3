"""Test helpers usable on CPython and MicroPython (no pytest features)."""


def approx(a, b, eps=0.001):
    return abs(a - b) <= eps
