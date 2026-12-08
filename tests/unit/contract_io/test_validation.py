"""validate_response: contract §13 rule 8 (FR-008)."""
from pathlib import Path

import pytest

from contract_io import ContractError, load_config, validate_response

REPO = Path(__file__).resolve().parents[3]
CONFIG = load_config(REPO / "contracts" / "example.config.json")


def request(src, dst):
    return {"request_id": "R4", "time_s": 1.0, "src": src, "dst": dst}


def test_valid_assignment_is_accepted():
    validate_response({"request_id": "R4", "elevator_id": "E2"}, request(0, 15), CONFIG)


def test_unknown_elevator_is_rejected():
    with pytest.raises(ContractError, match=r"R4.*'E9'.*rule 8"):
        validate_response({"request_id": "R4", "elevator_id": "E9"}, request(0, 15), CONFIG)


def test_elevator_not_serving_src_is_rejected():
    with pytest.raises(ContractError, match=r"'E2'.*src floor 3"):
        validate_response({"request_id": "R4", "elevator_id": "E2"}, request(3, 15), CONFIG)


def test_elevator_not_serving_dst_is_rejected():
    with pytest.raises(ContractError, match=r"'E2'.*dst floor 5"):
        validate_response({"request_id": "R4", "elevator_id": "E2"}, request(15, 5), CONFIG)


def test_response_for_another_request_is_rejected():
    with pytest.raises(ContractError, match="R7"):
        validate_response({"request_id": "R7", "elevator_id": "E1"}, request(0, 7), CONFIG)
