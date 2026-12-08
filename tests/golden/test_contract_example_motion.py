"""Golden test, motion part: the contract §12 example (R1: 0 -> 7 on E1).

The 7-floor trip on E1 takes 11.417 s. The full check (PICKUP 5.100, DROPOFF 22.217 with
boarding std = 0) needs the simulator and is completed in that feature (FR-021, SC-003).
"""
from pathlib import Path

from contract_io import load_config
from elevator_core.rules import ElevatorSpec, MotionModel

REPO = Path(__file__).resolve().parents[2]


def test_seven_floor_trip_on_e1_matches_contract_example():
    config = load_config(REPO / "contracts" / "example.config.json")
    e1 = ElevatorSpec.from_dict(config["building"]["elevators"][0])
    assert abs(MotionModel(e1).travel_time(7) - 11.417) <= 0.001
