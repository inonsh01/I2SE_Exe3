"""SimElevator: the fixed elevator rules (005 US1 basics, US2 rules)."""
import random

from elevator_core.rules import ElevatorSpec, MotionModel
from sim_fixtures import Driver, RecordingSink, example, lift
from simulator.elevator import SimElevator
from simulator.trip import Trip

E1 = example(std=0.0)["building"]["elevators"][0]
MOTION = MotionModel(ElevatorSpec.from_dict(E1))
T = MOTION.travel_time


def approx(a, b):
    return abs(a - b) < 0.001


def make(elevator_dict=E1, seed=42):
    sink = RecordingSink()
    elevator = SimElevator(ElevatorSpec.from_dict(elevator_dict), random.Random(seed), sink)
    return elevator, sink, Driver(elevator)


def trip(rid, time_s, src, dst):
    return Trip.from_request({"request_id": rid, "time_s": time_s, "src": src, "dst": dst})


# --- Basics (US1) -------------------------------------------------------------------------


def test_golden_contract_example():
    elevator, sink, driver = make()
    driver.assign(trip("R1", 3.1, 0, 7), 3.1)
    driver.run()
    assert sink.rows[0][:2] == ("PICKUP", "R1") and approx(sink.rows[0][2], 5.100)
    assert sink.rows[0][3] == 0
    assert sink.rows[1][:2] == ("DROPOFF", "R1") and approx(sink.rows[1][2], 22.217)
    assert sink.rows[1][3] == 7
    assert elevator.phase == "idle" and elevator.floor == 7 and elevator.queue.as_list() == []


def test_idle_elevator_drives_to_src_and_reports_each_floor():
    elevator, sink, driver = make()
    driver.assign(trip("R1", 0.0, 5, 2), 0.0)
    driver.run()
    pickup = sink.times("PICKUP", "R1")[0]
    assert approx(pickup, T(5) + 2.0)
    passed = [s["floor"] for s in sink.states if s["time_s"] < T(5)]
    assert [f for f in passed if f in (1, 2, 3, 4)] == [1, 2, 3, 4]


def test_stop_sequence_exits_then_boarding():
    elevator, sink, driver = make()
    driver.assign(trip("A", 0.0, 0, 5), 0.0)
    driver.assign(trip("B", 0.0, 0, 5), 0.0)
    driver.assign(trip("C", 0.0, 5, 9), 0.0)
    driver.run()
    closing_at_0 = 2.0 + 1.2 * 2
    open_at_5 = closing_at_0 + 2.5 + T(5) + 2.0
    assert approx(sink.times("DROPOFF", "A")[0], open_at_5)
    assert approx(sink.times("PICKUP", "C")[0], open_at_5)
    closing_at_5 = open_at_5 + 1.2 * 3
    assert approx(sink.times("DROPOFF", "C")[0], closing_at_5 + 2.5 + T(4) + 2.0)


def test_stop_leaves_the_queue_when_doors_start_closing():
    elevator, sink, driver = make()
    driver.assign(trip("A", 0.0, 0, 5), 0.0)
    driver.assign(trip("C", 0.0, 5, 9), 0.0)
    driver.run()
    open_at_5 = 2.0 + 1.2 + 2.5 + T(5) + 2.0
    arrive_5 = open_at_5 - 2.0
    closing_5 = open_at_5 + 2.4
    arrival = [s for s in sink.states if approx(s["time_s"], arrive_5)][-1]
    assert arrival["floor"] == 5 and arrival["queue"] == [5, 9] and arrival["persons"] == 1
    closing = [s for s in sink.states if approx(s["time_s"], closing_5)][-1]
    assert closing["queue"] == [9] and closing["persons"] == 1


def test_state_fields():
    elevator, sink, driver = make()
    driver.assign(trip("R1", 0.0, 0, 7), 0.0)
    driver.run(until=4.0)  # boarding finished at 3.2, doors closing
    state = elevator.to_state(4.0)
    assert set(state) == {"elevator_id", "time_s", "floor", "queue", "persons", "load_kg"}
    assert state["elevator_id"] == "E1" and state["floor"] == 0 and state["queue"] == [7]
    assert state["persons"] == 1 and approx(state["load_kg"], 1000 / 13)
