"""Record the large shared vectors by self-simulation (CPython only; research R8).

Without the simulator, realistic ElevatorState messages are produced by letting each elevator
follow its own predicted timeline: before every request, stops whose predicted doors-open time
has passed are removed from its queue and passengers board or leave accordingly.

Usage (from the repository root):
    python tests/vectors/record_scenario.py           # write the recorded vectors
    python tests/vectors/record_scenario.py --check   # fail if re-recording differs from the files
"""
import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests" / "vectors")]

from elevator_core.allocation import ElevatorModel, NearestAllocator, SmartAllocator  # noqa: E402
from elevator_core.rules import ElevatorSpec  # noqa: E402
from vector_runner import run_vector  # noqa: E402

SEED = 2026
REQUESTS = 30
DURATION_S = 150.0
NEAR_TIE_LOW, NEAR_TIE_HIGH = 0.005, 0.015  # FR-020: keep decisions away from the 0.01 tolerance
OUT_SMART = ROOT / "tests" / "vectors" / "recorded-smart-30.json"
OUT_LEARN = ROOT / "tests" / "vectors" / "recorded-smart-learn-30.json"
LEARN_WEIGHT = 0.5  # D26
OUT_NEAREST = ROOT / "tests" / "vectors" / "recorded-nearest-30.json"


def scenario_config():
    """The contract example extended to 4 elevators (E3, E4 copies of E1 at other floors)."""
    config = json.loads((ROOT / "contracts" / "example.config.json").read_text())
    elevators = config["building"]["elevators"]
    for new_id, initial in (("E3", 5), ("E4", 15)):
        clone = json.loads(json.dumps(elevators[0]))
        clone["id"] = new_id
        clone["initial_floor"] = initial
        elevators.append(clone)
    return config


def draw_requests(rng):
    """Office-like mix: half from the lobby, a quarter to the lobby, a quarter between floors."""
    times = sorted(round(rng.uniform(0.0, DURATION_S), 3) for _ in range(REQUESTS))
    requests = []
    for number, time_s in enumerate(times, start=1):
        while True:
            roll = rng.random()
            if roll < 0.5:
                src, dst = 0, rng.randint(1, 20)
            elif roll < 0.75:
                src, dst = rng.randint(1, 20), 0
            else:
                src, dst = rng.randint(-2, 20), rng.randint(-2, 20)
            if src != dst:
                break
        requests.append({"request_id": f"R{number}", "time_s": time_s, "src": src, "dst": dst})
    return requests


def advance(model, now):
    """Move one simulated elevator along its own predicted timeline up to `now`.
    Returns the ElevatorState message to report at `now`."""
    stop_times = model.timeline(model.time).stop_times()
    reached = [(floor, t) for floor, t in stop_times if t <= now]
    if reached:
        floor, doors_open = reached[-1]
        remaining = [f for f, _t in stop_times[len(reached):]]
        model.sync({
            "elevator_id": model.spec.id,
            "time_s": round(doors_open + model.spec.door_close_s, 3),
            "floor": floor,
            "queue": remaining,
        })
    return {
        "elevator_id": model.spec.id,
        "time_s": now,
        "floor": model.floor,
        "queue": model.queue.as_list(),
        "persons": model.on_board_count(),
    }


def near_tie(decision):
    costs = sorted(d[1] for d in decision)
    if len(costs) < 2:
        return None
    gap = costs[1] - costs[0]
    return gap if NEAR_TIE_LOW <= gap <= NEAR_TIE_HIGH else None


def record():
    rng = random.Random(SEED)
    config = scenario_config()
    world = [ElevatorModel(ElevatorSpec.from_dict(e)) for e in config["building"]["elevators"]]
    smart = SmartAllocator()
    smart.on_config(config)
    messages = [config]
    answers = []
    for request in draw_requests(rng):
        for model in world:
            state = advance(model, request["time_s"])
            messages.append(state)
            smart.on_state(state)
        messages.append(request)
        chosen = smart.on_request(request)
        gap = near_tie(smart.last_decision)
        if gap is not None:
            raise SystemExit(f"{request['request_id']}: cost gap {gap:.4f} is near the tie "
                             "tolerance; change SEED")
        answers.append({"request_id": request["request_id"], "elevator_id": chosen})
        for model in world:
            if model.spec.id == chosen:
                if not model.queue.as_list():
                    model.time = request["time_s"]  # an idle elevator starts moving now
                model.commit(request)

    smart_vector = {
        "name": "recorded-smart-30",
        "description": (f"Recorded by tests/vectors/record_scenario.py (seed {SEED}): "
                        f"{REQUESTS} office-like requests over {DURATION_S:.0f} s on the contract "
                        "example extended to 4 elevators, states self-simulated from predicted "
                        "timelines. Frozen after review; re-record only on purpose."),
        "algorithm": "smart",
        "params": {},
        "messages": messages,
        "expected": answers,
    }
    learning = SmartAllocator(learn_weight=LEARN_WEIGHT)
    learning_answers = []
    for msg in messages:
        if "building" in msg:
            learning.on_config(msg)
        elif "queue" in msg:
            learning.on_state(msg)
        else:
            chosen = learning.on_request(msg)
            gap = near_tie(learning.last_decision)
            if gap is not None:
                raise SystemExit(f"{msg['request_id']}: learning cost gap {gap:.4f} is near the "
                                 "tie tolerance; change SEED")
            learning_answers.append({"request_id": msg["request_id"], "elevator_id": chosen})
    learn_vector = dict(smart_vector)
    learn_vector.update({
        "name": "recorded-smart-learn-30",
        "description": "Same messages as recorded-smart-30, answered by the smart algorithm "
                       f"learning the demand (D26, learn_weight {LEARN_WEIGHT}).",
        "params": {"learn_weight": LEARN_WEIGHT},
        "expected": learning_answers,
    })
    nearest = NearestAllocator()
    nearest_answers = []
    for msg in messages:
        if "building" in msg:
            nearest.on_config(msg)
        elif "queue" in msg:
            nearest.on_state(msg)
        else:
            nearest_answers.append({"request_id": msg["request_id"],
                                    "elevator_id": nearest.on_request(msg)})
    nearest_vector = dict(smart_vector)
    nearest_vector.update({
        "name": "recorded-nearest-30",
        "description": "Same messages as recorded-smart-30, answered by the nearest-elevator "
                       "baseline (A5).",
        "algorithm": "nearest",
        "expected": nearest_answers,
    })
    for vector in (smart_vector, learn_vector, nearest_vector):
        assert run_vector(vector) == [], vector["name"]
    return smart_vector, learn_vector, nearest_vector


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="compare a fresh recording with the committed files")
    args = parser.parse_args()
    vectors = record()
    pairs = list(zip((OUT_SMART, OUT_LEARN, OUT_NEAREST), vectors))
    if args.check:
        stale = [p.name for p, v in pairs if not p.exists() or json.loads(p.read_text()) != v]
        if stale:
            raise SystemExit("recorded vectors differ from a fresh recording: " + ", ".join(stale))
        print("recorded vectors are up to date")
        return
    for path, vector in pairs:
        path.write_text(json.dumps(vector, indent=1) + "\n")
        print("wrote", path.relative_to(ROOT))


if __name__ == "__main__":
    main()
