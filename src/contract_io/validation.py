"""Validate an algorithm Response against its Request and the config (contract §13 rule 8).

Design: decision D10 (an invalid response counts as a failure in the simulator).
"""
from contract_io.errors import ContractError
from elevator_core.rules import floors_from_contract


def validate_response(response, request, config):
    """Raise ContractError unless the chosen elevator exists and serves both src and dst."""
    rid = request["request_id"]
    if response.get("request_id") != rid:
        raise ContractError(
            f"response {response.get('request_id')}: does not answer request {rid}"
        )
    eid = response.get("elevator_id")
    for elevator in config["building"]["elevators"]:
        if elevator["id"] == eid:
            floors = floors_from_contract(elevator["floors"])
            for label in ("src", "dst"):
                if request[label] not in floors:
                    raise ContractError(
                        f"response {rid}: elevator '{eid}' does not serve {label} floor "
                        f"{request[label]} (contract §13 rule 8)"
                    )
            return
    raise ContractError(f"response {rid}: unknown elevator '{eid}' (contract §13 rule 8)")
