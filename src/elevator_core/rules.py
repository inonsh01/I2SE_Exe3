"""Shared elevator rules: floor sets, elevator specs, motion and the LOOK stop queue.

Runs unchanged on CPython and MicroPython (D11): plain classes, math and json only.
Design: decisions D1 (LOOK, direction-aware pickups), D8 (motion), D9 (direction),
low-level-design.md §1, research.md R6-R8.
"""
import math


def floors_from_contract(floors):
    """Return the set of integer floors described by a contract `Floors` value.

    `floors` is either {"min": a, "max": b} (inclusive range) or a list of floors.
    Input is assumed valid (validated by contract_io).
    """
    if isinstance(floors, dict):
        return set(range(floors["min"], floors["max"] + 1))
    return set(floors)
