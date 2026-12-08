"""Allocation interface shared by every algorithm (implementations arrive in feature 002).

MicroPython-compatible: a plain base class instead of abc (research R6).
Design: low-level-design.md §1, decision D13 (the algorithm reacts to contract messages only).
"""


class Allocator:
    """Base class for allocation algorithms. Subclasses override all three methods."""

    def on_config(self, config):
        """Called once with the SimulationConfig dict."""
        raise NotImplementedError

    def on_state(self, state):
        """Called with each ElevatorState dict."""
        raise NotImplementedError

    def on_request(self, request):
        """Called with each Request dict. Returns the chosen elevator_id (str)."""
        raise NotImplementedError
