"""Load and validate the simulation config: contract schema + §13 rules 1-5 and 7.

Design: decisions P1, D18; research.md R2 (schema in place), R3 (one check per rule).
The schema is read from contracts/ and never copied (single source of truth).
"""
import json
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match

from contract_io.errors import ContractError
from elevator_core.rules import floors_from_contract

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "contracts" / "elevator-contract.schema.json"

_validator = None


def _get_validator():
    global _validator
    if _validator is None:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        _validator = Draft202012Validator(schema)
    return _validator


def load_config(path):
    """Read a config file, validate it, and return it unchanged (contract shape)."""
    path = Path(path)
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ContractError(f"{path.name}: not valid JSON ({e.msg}, line {e.lineno})") from None
    check_config(config)
    return config


def check_config(config):
    """Validate an in-memory config dict. Raises ContractError on the first problem."""
    _check_schema(config)
    building = config["building"]
    _check_ranges(building)  # rule 4 first: later rules need valid floor sets
    _check_unique_ids(building)  # rule 1
    _check_elevator_floors(building)  # rule 2
    _check_initial_floors(building)  # rule 3
    _check_boarding_times(building)  # rule 5
    _check_lobby(building)  # rule 7


def _format_path(parts):
    text = ""
    for part in parts:
        if isinstance(part, int):
            text += f"[{part}]"
        else:
            text += ("." if text else "") + str(part)
    return text or "(root)"


def _check_schema(config):
    error = best_match(_get_validator().iter_errors(config))
    if error is None:
        return
    where = _format_path(error.absolute_path)
    if error.validator == "additionalProperties" and isinstance(error.instance, dict):
        allowed = set(error.schema.get("properties", {}))
        extra = sorted(k for k in error.instance if k not in allowed)
        raise ContractError(f"{where}: unknown key {', '.join(repr(k) for k in extra)} (schema)")
    if error.validator == "required":
        missing = [k for k in error.validator_value if k not in error.instance]
        raise ContractError(f"{where}: missing required key {', '.join(repr(k) for k in missing)} (schema)")
    raise ContractError(f"{where}: {error.message} (schema)")


def _elevator_name(elevator):
    return f"elevator '{elevator['id']}'"


def _check_ranges(building):
    floors = building["floors"]
    if isinstance(floors, dict) and floors["max"] < floors["min"]:
        raise ContractError(
            f"building.floors: max ({floors['max']}) is less than min ({floors['min']}) "
            "(contract §13 rule 4)"
        )
    for elevator in building["elevators"]:
        floors = elevator["floors"]
        if isinstance(floors, dict) and floors["max"] < floors["min"]:
            raise ContractError(
                f"{_elevator_name(elevator)}: floors max ({floors['max']}) is less than "
                f"min ({floors['min']}) (contract §13 rule 4)"
            )


def _check_unique_ids(building):
    seen = set()
    for elevator in building["elevators"]:
        if elevator["id"] in seen:
            raise ContractError(
                f"building.elevators: duplicate elevator id '{elevator['id']}' (contract §13 rule 1)"
            )
        seen.add(elevator["id"])


def _check_elevator_floors(building):
    building_floors = floors_from_contract(building["floors"])
    for elevator in building["elevators"]:
        outside = sorted(floors_from_contract(elevator["floors"]) - building_floors)
        if outside:
            raise ContractError(
                f"{_elevator_name(elevator)}: floor {outside[0]} is not a building floor "
                "(contract §13 rule 2)"
            )


def _check_initial_floors(building):
    for elevator in building["elevators"]:
        if elevator["initial_floor"] not in floors_from_contract(elevator["floors"]):
            raise ContractError(
                f"{_elevator_name(elevator)}: initial_floor {elevator['initial_floor']} is not one "
                "of its floors (contract §13 rule 3)"
            )


def _check_boarding_times(building):
    for elevator in building["elevators"]:
        boarding = elevator["boarding_time_s"]
        if boarding["min"] > boarding["mean"]:
            raise ContractError(
                f"{_elevator_name(elevator)}: boarding_time_s.min ({boarding['min']}) is greater "
                f"than mean ({boarding['mean']}) (contract §13 rule 5)"
            )


def _check_lobby(building):
    lobby = building.get("metadata", {}).get("lobby_floor")
    if lobby is not None and lobby not in floors_from_contract(building["floors"]):
        raise ContractError(
            f"metadata.lobby_floor {lobby} is not a building floor (contract §13 rule 7)"
        )
