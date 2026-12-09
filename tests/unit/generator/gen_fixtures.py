"""Shared helpers for the generator tests (pytest only)."""
from pathlib import Path

from contract_io import load_config

REPO = Path(__file__).resolve().parents[3]
EXAMPLE_PATH = REPO / "contracts" / "example.config.json"
EXAMPLE = load_config(EXAMPLE_PATH)


def lift(id, floors, initial_floor=None):
    """An elevator dict with the contract example E1's motion values."""
    if initial_floor is None:
        initial_floor = floors["min"] if isinstance(floors, dict) else min(floors)
    return {
        "id": id,
        "floors": floors,
        "initial_floor": initial_floor,
        "max_weight_kg": 1000,
        "max_persons": 13,
        "door_open_s": 2.0,
        "door_close_s": 2.5,
        "max_speed_floors_per_s": 0.8,
        "acceleration_floors_per_s2": 0.3,
        "boarding_time_s": {"mean": 1.2, "std": 0.3, "min": 0.3},
    }


def config(floors, elevators, metadata=None, seed=1):
    """A contract SimulationConfig dict."""
    building = {"name": "Test", "floors": floors, "elevators": elevators}
    if metadata is not None:
        building["metadata"] = metadata
    return {"seed": seed, "building": building}


def count_kinds(requests, lobby):
    """Shares of (from-lobby, between, to-lobby) trips."""
    n = len(requests)
    from_lobby = sum(1 for r in requests if r["src"] == lobby)
    to_lobby = sum(1 for r in requests if r["dst"] == lobby)
    return from_lobby / n, (n - from_lobby - to_lobby) / n, to_lobby / n
