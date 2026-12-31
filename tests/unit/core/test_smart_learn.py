"""SmartAllocator learning the demand (D26). MicroPython-compatible style."""
from alloc_fixtures import config, elevator, request, state
from elevator_core.allocation import LearnedDemand, SmartAllocator
from elevator_core.protocol import AlgorithmSession

TWO = config([elevator("E1"), elevator("E2")])


def choose_after_lobby_requests(allocator):
    """Requests from the lobby, then one from floor 3 while E1 is idle in the lobby and E2 at 8."""
    session = AlgorithmSession(allocator)
    session.handle(TWO)
    for i in range(4):
        session.handle(request("R%d" % i, i, 0, 5))
    session.handle(state("E1", 100, 0, []))
    session.handle(state("E2", 100, 8, []))
    return session.handle(request("R9", 100, 3, 15))["elevator_id"]


def test_without_learning_the_cheaper_elevator_leaves_the_lobby():
    assert choose_after_lobby_requests(SmartAllocator()) == "E1"


def test_learning_keeps_an_elevator_at_the_busy_floor():
    assert choose_after_lobby_requests(SmartAllocator(learn_weight=1.0)) == "E2"


def test_shares_of_the_recent_requests():
    demand = LearnedDemand()
    for time_s, src in ((0, 0), (1, 0), (2, 0), (3, 7)):
        demand.add(time_s, src)
    assert demand.shares(10) == {0: 0.75, 7: 0.25}


def test_old_requests_are_forgotten():
    demand = LearnedDemand(window_s=300.0)
    demand.add(0, 0)
    demand.add(200, 7)
    assert demand.shares(400) == {7: 1.0}
    assert demand.shares(1000) == {}
