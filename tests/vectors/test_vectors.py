"""Shared vectors on CPython: replies, schema validity of every message, unique names (T3)."""
import json
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from contract_io import check_config
from contract_io.config import SCHEMA_PATH
from elevator_core.protocol import CONFIG, REQUEST, STATE, classify

VECTOR_DIR = Path(__file__).parent
sys.path.insert(0, str(VECTOR_DIR))
from vector_runner import load_vector, run_vector  # noqa: E402

FILES = sorted(VECTOR_DIR.glob("*.json"))
DEFS = json.loads(SCHEMA_PATH.read_text())["$defs"]
VALIDATORS = {
    kind: Draft202012Validator({"$ref": "#/$defs/" + name, "$defs": DEFS})
    for kind, name in ((REQUEST, "Request"), (STATE, "ElevatorState"))
}
RESPONSE = Draft202012Validator({"$ref": "#/$defs/Response", "$defs": DEFS})


def test_there_are_vectors():
    assert len(FILES) >= 12


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_vector_replies(path):
    assert run_vector(load_vector(path)) == []


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_vector_messages_follow_the_contract(path):
    vector = load_vector(path)
    assert set(vector) == {"name", "description", "algorithm", "params", "messages", "expected"}
    first, *rest = vector["messages"]
    assert classify(first) == CONFIG
    check_config(first)
    for msg in rest:
        kind = classify(msg)
        assert kind in VALIDATORS, msg
        VALIDATORS[kind].validate(msg)
    for reply in vector["expected"]:
        RESPONSE.validate(reply)
    requests = [m for m in rest if classify(m) == REQUEST]
    assert [r["request_id"] for r in requests] == [e["request_id"] for e in vector["expected"]]


def test_vector_names_are_unique():
    names = [load_vector(p)["name"] for p in FILES]
    assert len(names) == len(set(names))
