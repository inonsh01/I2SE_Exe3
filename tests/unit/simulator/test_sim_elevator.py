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


# --- Rules (US2) --------------------------------------------------------------------------

from sim_fixtures import lift  # noqa: E402
from simulator.elevator import draw_boarding_time  # noqa: E402


def test_direction_aware_pickup_waits_for_the_down_pass():
    elevator, sink, driver = make(lift(initial_floor=4))
    driver.assign(trip("A", 0.0, 7, 10), 0.0)
    driver.assign(trip("B", 0.0, 8, 2), 0.0)
    assert elevator.queue.as_list() == [7, 10, 8, 2]
    driver.run()
    assert sink.times("PICKUP", "B")[0] > sink.times("DROPOFF", "A")[0]


def test_full_elevator_retries_when_doors_start_closing():
    elevator, sink, driver = make(lift(max_persons=2))
    trips = [trip("A", 0.0, 0, 5), trip("B", 0.0, 0, 6), trip("C", 0.0, 0, 7)]
    for t in trips:
        driver.assign(t, 0.0)
    driver.run()
    assert [r for r in sink.rows if r[0] == "PICKUP"] == [("PICKUP", "A", 2.0, 0), ("PICKUP", "B", 2.0, 0)]
    assert len(sink.retries) == 1 and sink.retries[0][0] == "C"
    assert approx(sink.retries[0][1], 2.0 + 1.2 * 2)
    assert trips[2].status == "retried"
    # the orphan destination 7 is still visited (D20)
    assert elevator.floor == 7 and any(s["floor"] == 7 and s["queue"][:1] == [7] for s in sink.states)


def test_joining_open_doors_boards_now_in_own_direction_only():
    elevator, sink, driver = make()
    driver.assign(trip("A", 0.0, 0, 5), 0.0)
    driver.assign(trip("B", 2.5, 0, 6), 2.5)    # doors open, leaving up: boards now
    driver.assign(trip("C", 2.6, 0, -1), 2.6)   # opposite direction: later pass
    driver.run()
    assert sink.times("PICKUP", "B") == [2.5]
    assert sink.times("PICKUP", "C")[0] > sink.times("DROPOFF", "B")[0]


def test_pickup_during_closing_reopens_the_doors():
    elevator, sink, driver = make()
    driver.assign(trip("A", 0.0, 0, 5), 0.0)    # closing 3.2 -> 5.7
    driver.assign(trip("B", 4.0, 0, 6), 4.0)
    driver.run()
    assert approx(sink.times("PICKUP", "B")[0], 5.7 + 2.0)


def test_full_elevator_does_not_reopen_at_its_own_floor():
    elevator, sink, driver = make(lift(max_persons=1))
    driver.assign(trip("A", 0.0, 0, 5), 0.0)    # closing 3.2 -> 5.7, full
    driver.assign(trip("B", 4.0, 0, 6), 4.0)
    assert elevator.queue.as_list() == [5, 0, 6]
    driver.run()
    assert sink.times("PICKUP", "B")[0] > sink.times("DROPOFF", "A")[0]


def test_stop_joins_trip_when_it_can_still_brake():
    elevator, sink, driver = make()
    driver.assign(trip("A", 0.0, 10, 12), 0.0)  # departs 0 -> 10 at t 0
    driver.assign(trip("B", 2.0, 3, 6), 2.0)    # position 0.6, stop point 1.2: 3 reachable
    assert elevator.queue.as_list()[:2] == [3, 6]
    driver.run()
    assert approx(sink.times("PICKUP", "B")[0], T(3) + 2.0)
    passed_before_3 = [s["floor"] for s in sink.states if s["time_s"] < T(3) - 1e-9]
    assert 4 not in passed_before_3              # the old trip's floor passes were dropped


def test_stop_too_close_to_brake_goes_on_a_later_pass():
    elevator, sink, driver = make()
    driver.assign(trip("A", 0.0, 10, 12), 0.0)
    driver.assign(trip("C", 7.0, 5, 8), 7.0)    # position 4.53, stop point 5.6: 5 unreachable
    assert elevator.queue.as_list() == [10, 12, 5, 8]
    driver.run()
    assert approx(sink.times("PICKUP", "A")[0], T(10) + 2.0)
    assert sink.times("PICKUP", "C")[0] > sink.times("DROPOFF", "A")[0]


def test_boarding_draw_and_exit_reuse():
    rng_a, rng_b = random.Random(42), random.Random(42)
    boarding = {"mean": 1.2, "std": 0.3, "min": 0.3}
    a = [draw_boarding_time(rng_a, boarding) for _ in range(200)]
    assert a == [draw_boarding_time(rng_b, boarding) for _ in range(200)]
    assert min(a) >= 0.3 and abs(sum(a) / len(a) - 1.2) < 0.1 and len(set(a)) > 100
    assert draw_boarding_time(random.Random(1), {"mean": 1.2, "std": 0.0, "min": 0.3}) == 1.2

    elevator, sink, driver = make(lift(std=0.3))
    rider = trip("A", 0.0, 0, 3)
    driver.assign(rider, 0.0)
    driver.run()
    dropoff = sink.times("DROPOFF", "A")[0]
    closing = [s["time_s"] for s in sink.states if s["floor"] == 3 and s["queue"] == []][0]
    assert approx(closing - dropoff, rider.boarding_time) and rider.boarding_time != 1.2
