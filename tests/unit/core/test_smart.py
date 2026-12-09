"""SmartAllocator (FR-010..FR-016, A1-A4). MicroPython-compatible style.

E1/E2 defaults (alloc_fixtures): v 0.8, a 0.3, doors 2.0 / 2.5, mean boarding 1.2, 13 persons.
travel_time: 1 floor 3.6515, 2 -> 5.1640, 3 -> 6.4167, 4 -> 7.6667, 5 -> 8.9167, 6 -> 10.1667,
11 -> 16.4167. Cost = (dropoff - t) + (pickup - t)^2 / 120.
"""
from alloc_fixtures import config, elevator, request, state
from helpers import approx
from elevator_core.allocation import ALGORITHMS, NearestAllocator, SmartAllocator
from elevator_core.protocol import AlgorithmSession

TWO = config([elevator("E1", floors={"min": 0, "max": 10}),
              elevator("E2", floors={"min": 0, "max": 10})], floors={"min": 0, "max": 10})


def run(messages, allocator):
    errors = []
    session = AlgorithmSession(allocator, on_error=errors.append)
    replies = []
    for msg in messages:
        reply = session.handle(msg)
        if reply is not None:
            replies.append(reply["elevator_id"])
    return replies, errors


def marginal(allocator, elevator_id):
    for eid, cost, _full in allocator.last_decision:
        if eid == elevator_id:
            return cost
    return None


# --- A1: marginal cost (allocation-method §3 worked example) ---------------------------

WORKED = [config([elevator("E1", floors={"min": 0, "max": 10}), elevator("E2")])]
WORKED += [request("R" + str(i), 0.0, 0, 15) for i in range(1, 7)]  # only E2 serves 15
WORKED += [state("E2", 8.0, 4, [15], persons=6), state("E1", 8.0, 0, []), request("N", 8.0, 5, 9)]


def test_worked_example_prefers_the_far_empty_elevator():
    # E1 (empty, at 0): N waits 8.9167 + 2 = 10.917, rides to 32.283
    #   -> 24.283 + 10.917^2/120 = 25.276
    # E2 (at 4, 6 riders to 15): N's own cost 19.284, but the 6 riders' dropoff moves
    #   from 26.417 to 42.885 (+16.468 each) -> marginal 118.093
    smart = SmartAllocator()
    replies, errors = run(WORKED, smart)
    assert errors == []
    assert replies[-1] == "E1"
    assert approx(marginal(smart, "E1"), 25.276)
    assert approx(marginal(smart, "E2"), 118.093)


def test_nearest_chooses_differently_on_the_worked_example():
    replies, _ = run(WORKED, NearestAllocator())
    assert replies[-1] == "E2"  # distance 1 vs 5


# --- A2: gradual priority ----------------------------------------------------------------

PRIORITY = [config([elevator("E1"), elevator("E2")]),
            state("E1", 0.0, 6, []), state("E2", 0.0, 20, [0]), request("A", 0.0, 9, 20),
            state("E1", 88.0, 6, [9, 20]), state("E2", 88.0, 4, []), request("B", 88.0, 3, 20),
            state("E1", 90.0, 6, [9, 20]), state("E2", 90.0, 4, [3, 20]), request("N", 90.0, 8, 20)]
# At t=90: A (9->20) has waited 90 s for E1 at floor 6; B (3->20) has waited 2 s for E2 at 4.
# N (8->20) on E1 is picked up on the way but delays A, who has waited 90 s.


def test_priority_protects_the_long_waiting_passenger():
    smart = SmartAllocator()
    replies, _ = run(PRIORITY, smart)
    assert replies == ["E1", "E2", "E2"]
    assert approx(marginal(smart, "E1"), 60.989)
    assert approx(marginal(smart, "E2"), 55.425)


def test_without_priority_the_smaller_plain_delay_wins():
    smart = SmartAllocator(use_priority=False)
    replies, _ = run(PRIORITY, smart)
    assert replies == ["E1", "E2", "E1"]
    assert approx(marginal(smart, "E1"), 46.731)
    assert approx(marginal(smart, "E2"), 52.001)


# --- A3: capacity --------------------------------------------------------------------------

CAPACITY = [TWO, state("E1", 10.0, 2, [5], persons=13), state("E2", 10.0, 9, [], persons=0),
            request("R7", 10.0, 3, 8)]
# E1 (full, at 2): pickup 15.652 (full), virtual dropoff 36.232 -> 26.498
# E2 (empty, at 9): pickup 22.167, dropoff 36.783 -> 26.783 + 12.167^2/120 = 28.017


def test_full_elevator_is_excluded():
    smart = SmartAllocator()
    replies, _ = run(CAPACITY, smart)
    assert replies == ["E2"]
    assert (("E1", True) in [(e, f) for e, _c, f in smart.last_decision])
    assert approx(marginal(smart, "E1"), 26.498)
    assert approx(marginal(smart, "E2"), 28.017)


def test_capacity_switch_off_allows_the_full_elevator():
    replies, _ = run(CAPACITY, SmartAllocator(use_capacity=False))
    assert replies == ["E1"]


def test_all_full_chooses_the_cheapest():
    msgs = [TWO, state("E1", 10.0, 2, [5], persons=13), state("E2", 10.0, 9, [10], persons=13),
            request("R8", 10.0, 3, 8)]
    smart = SmartAllocator()
    replies, _ = run(msgs, smart)
    assert replies == ["E1"]  # 26.498 vs 38.861, both full


# --- A4: ties --------------------------------------------------------------------------------

def test_costs_within_tolerance_go_to_config_order():
    # E1 at 2 and E2 at 4 are both 1 floor from src 3; E2 closes its doors 0.003 s faster,
    # so it is 0.003 cheaper - inside the 0.01 tolerance, so E1 (listed first) wins
    cfg = config([elevator("E1", floors={"min": 0, "max": 10}),
                  elevator("E2", floors={"min": 0, "max": 10}, door_close=2.497)],
                 floors={"min": 0, "max": 10})
    smart = SmartAllocator()
    replies, _ = run([cfg, state("E1", 0.0, 2, []), state("E2", 0.0, 4, []),
                      request("R1", 0.0, 3, 8)], smart)
    assert replies == ["E1"]
    gap = marginal(smart, "E1") - marginal(smart, "E2")
    assert 0 < gap < 0.005


# --- commit, errors, parameters ----------------------------------------------------------

def test_committed_passenger_counts_in_the_next_decision():
    smart = SmartAllocator()
    msgs = [TWO, state("E1", 0.0, 0, []), state("E2", 0.0, 10, []), request("R1", 0.0, 1, 5)]
    run(msgs, smart)
    first = marginal(smart, "E1")
    smart.on_request(request("R2", 0.0, 1, 5))
    assert approx(first, 19.284)
    assert approx(marginal(smart, "E1"), 21.684)  # R2 now also delays R1 by its boarding


def test_unanswerable_request_is_reported():
    cfg = config([elevator("E1", floors=[0, 1, 2]), elevator("E2", floors=[0, 8, 9])])
    replies, errors = run([cfg, request("R1", 0.0, 1, 9)], SmartAllocator())
    assert replies == [] and len(errors) == 1


def test_defaults_and_registration():
    smart = SmartAllocator()
    assert smart.wait_scale == 120
    assert smart.tie_tolerance == 0.01
    assert smart.use_priority and smart.use_capacity
    assert ALGORITHMS["smart"] is SmartAllocator


# --- prefer restricted (011 research R1, D24) ----------------------------------------------

ZONED = config([elevator("E1"), elevator("E2", floors=[0, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20])])
ZONED_START = [ZONED, state("E1", 0.0, 0, []), state("E2", 0.0, 10, [])]


def zoned_gap():
    """How much more the restricted E2 costs than E1 for 0 -> 15 from the start positions."""
    smart = SmartAllocator()
    replies, _ = run(ZONED_START + [request("R1", 0.0, 0, 15)], smart)
    assert replies == ["E1"]
    return marginal(smart, "E2") - marginal(smart, "E1")


def test_prefer_restricted_is_off_by_default():
    assert SmartAllocator().prefer_restricted_s == 0


def test_restricted_elevator_chosen_within_the_margin():
    gap = zoned_gap()
    assert gap > 5
    replies, _ = run(ZONED_START + [request("R1", 0.0, 0, 15)],
                     SmartAllocator(prefer_restricted_s=gap + 1))
    assert replies == ["E2"]


def test_cheapest_chosen_beyond_the_margin():
    gap = zoned_gap()
    replies, _ = run(ZONED_START + [request("R1", 0.0, 0, 15)],
                     SmartAllocator(prefer_restricted_s=gap - 1))
    assert replies == ["E1"]


def test_restricted_elevator_predicted_full_is_not_preferred():
    msgs = [ZONED, state("E1", 0.0, 0, []), state("E2", 0.0, 10, [20], persons=13),
            request("R1", 0.0, 15, 18)]
    smart = SmartAllocator(prefer_restricted_s=1000)
    replies, _ = run(msgs, smart)
    assert ("E2", True) in [(e, f) for e, _c, f in smart.last_decision]
    assert replies == ["E1"]


def test_prefer_restricted_ties_go_to_config_order():
    replies, _ = run([TWO, state("E1", 0.0, 2, []), state("E2", 0.0, 4, []),
                      request("R1", 0.0, 3, 8)], SmartAllocator(prefer_restricted_s=30))
    assert replies == ["E1"]  # same number of floors: the first listed
