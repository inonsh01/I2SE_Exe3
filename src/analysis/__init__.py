"""Analysis and run checker (feature 006): metrics, comparison, charts, invariants.

Charts live in analysis.charts (imports matplotlib), so importing this package does not.
"""
from analysis.checker import CheckReport, RuleResult, check_run
from analysis.metrics import Metrics, Stat, compare, same_passengers
from analysis.run import Journey, RunData

__all__ = ["RunData", "Journey", "Metrics", "Stat", "compare", "same_passengers", "check_run",
           "CheckReport", "RuleResult"]
