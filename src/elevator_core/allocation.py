"""Allocation: the Allocator interface, the algorithm's elevator model, timelines, cost,
and the two algorithms (smart marginal cost and the nearest-elevator baseline).

MicroPython-compatible (D11): plain classes, no copy/abc/dataclasses, no reliance on dict order.
Design: decisions A1-A5, D1 (LOOK, direction-aware pickups), D5 (capacity), D6 (doors-open
times), D7 (stop sequence), D8 (motion), D9 (state reports), D13, D19;
allocation-method.md; specs/002-allocation-core/research.md R2-R6.
"""
from elevator_core.rules import DOWN, IDLE, UP, ElevatorSpec, LookQueue, MotionModel


class Allocator:
    """Base class for allocation algorithms. Subclasses override all three methods."""

    def on_config(self, config):
        """Called once with the SimulationConfig dict."""
        raise NotImplementedError

    def on_state(self, state):
        """Called with each ElevatorState dict."""
        raise NotImplementedError

    def on_request(self, request):
        """Called with each Request dict. Returns the chosen elevator_id (str)."""
        raise NotImplementedError


def infer_direction(floor, queue):
    """Direction of travel from the reported floor and queue (D9)."""
    for stop in queue:
        if stop > floor:
            return UP
        if stop < floor:
            return DOWN
    return IDLE


WAITING = "waiting"
ON_BOARD = "on_board"


class AssignedPassenger:
    """A committed request as the algorithm tracks it (internal, not a contract message)."""

    def __init__(self, request_id, request_time, src, dst, status=WAITING, pickup_time=None):
        self.request_id = request_id
        self.request_time = request_time
        self.src = src
        self.dst = dst
        self.direction = UP if dst > src else DOWN
        self.status = status
        self.pickup_time = pickup_time

    @classmethod
    def from_request(cls, request):
        return cls(request["request_id"], float(request["time_s"]), request["src"], request["dst"])

    def copy(self):
        return AssignedPassenger(self.request_id, self.request_time, self.src, self.dst,
                                 self.status, self.pickup_time)


def _leaving_direction(stops, index):
    """Direction from stops[index] toward the next floor in the list (None if none)."""
    if index + 1 >= len(stops):
        return None
    here, nxt = stops[index], stops[index + 1]
    if nxt > here:
        return UP
    if nxt < here:
        return DOWN
    return None


def _served_indices(old, new):
    """Indices of `old` stops the elevator has served, given the reported queue `new`
    (research R3 step 1)."""
    for k in range(len(old) + 1):
        if old[k:] == new:
            return list(range(k))
    remaining = list(new)
    served = []
    for index, floor in enumerate(old):
        if floor in remaining:
            remaining.remove(floor)
        else:
            served.append(index)
    return served


def _has_in_order(queue, first, second):
    """True if `first` appears in queue and `second` appears after it."""
    for index, floor in enumerate(queue):
        if floor == first:
            return second in queue[index + 1:]
    return False


class Timeline:
    """Predicted doors-open pickup/dropoff times and full-at-pickup flags of one elevator."""

    def __init__(self, order, pickups, dropoffs, full, stop_times=None):
        self._stop_times = stop_times or []
        self._order = order
        self._pickups = pickups
        self._dropoffs = dropoffs
        self._full = full

    def pickup_time(self, request_id):
        return self._pickups[request_id]

    def dropoff_time(self, request_id):
        return self._dropoffs[request_id]

    def is_full_at_pickup(self, request_id):
        return self._full.get(request_id, False)

    def has(self, request_id):
        return request_id in self._pickups and request_id in self._dropoffs

    def request_ids(self):
        return list(self._order)

    def stop_times(self):
        """[(floor, doors-open time)] for every stop in queue order."""
        return list(self._stop_times)


class CostFunction:
    """Per-passenger cost (A2): total time plus a waiting penalty that grows with the wait."""

    def __init__(self, wait_scale=1200, use_priority=True):
        self.wait_scale = wait_scale
        self.use_priority = use_priority

    def passenger_cost(self, request_time, pickup, dropoff):
        cost = dropoff - request_time
        if self.use_priority:
            wait = pickup - request_time
            cost += wait * wait / self.wait_scale
        return cost

    def total(self, timeline, passengers):
        """Sum over the passengers the timeline has predictions for."""
        total = 0.0
        for p in passengers:
            if timeline.has(p.request_id):
                total += self.passenger_cost(p.request_time, timeline.pickup_time(p.request_id),
                                             timeline.dropoff_time(p.request_id))
        return total


class ElevatorModel:
    """The algorithm's prediction of one elevator, corrected by every ElevatorState."""

    def __init__(self, spec, motion=None):
        self.spec = spec
        self.motion = motion if motion is not None else MotionModel(spec)
        self.floor = spec.initial_floor
        self.time = 0.0
        self.queue = LookQueue()
        self.passengers = []
        self.persons = None

    # --- corrections from ElevatorState (research R3) -------------------------

    def sync(self, state):
        old = self.queue.as_list()
        new = list(state["queue"])
        time_s = float(state["time_s"])
        boarded_now = []
        for index in _served_indices(old, new):
            stop = old[index]
            leaving = _leaving_direction(old, index)
            if leaving is None and index == len(old) - 1 and new:
                leaving = UP if new[0] > stop else (DOWN if new[0] < stop else None)
            # exits first (D7)
            self.passengers = [p for p in self.passengers
                               if not (p.status == ON_BOARD and p.dst == stop)]
            # then direction-aware boarding (D1)
            for p in self.passengers:
                if p.status == WAITING and p.src == stop and p.direction == leaving:
                    p.status = ON_BOARD
                    p.pickup_time = time_s
                    boarded_now.append(p)

        persons = state.get("persons")
        if persons is not None:
            excess = self._own_on_board() - persons
            while excess > 0 and boarded_now:
                self.passengers.remove(boarded_now.pop())  # found it full: will retry (D4)
                excess -= 1

        self.passengers = [p for p in self.passengers if self._still_expected(p, new)]
        self.floor = state["floor"]
        self.time = time_s
        self.persons = persons
        self.queue = LookQueue(new, infer_direction(self.floor, new))

    @staticmethod
    def _still_expected(p, queue):
        if p.status == ON_BOARD:
            return p.dst in queue
        return _has_in_order(queue, p.src, p.dst)

    def _own_on_board(self):
        return len([p for p in self.passengers if p.status == ON_BOARD])

    def on_board_count(self):
        return self.persons if self.persons is not None else self._own_on_board()

    # --- assignments -----------------------------------------------------------

    def commit(self, request):
        self.queue.insert_trip(request["src"], request["dst"], self.floor)
        self.passengers.append(AssignedPassenger.from_request(request))
        self.queue.repair([(p.src, p.dst) for p in self.passengers if p.status == WAITING],
                          self.floor)

    def copy(self):
        other = ElevatorModel(self.spec, self.motion)
        other.floor = self.floor
        other.time = self.time
        other.queue = LookQueue(self.queue.as_list(), self.queue.direction)
        other.passengers = [p.copy() for p in self.passengers]
        other.persons = self.persons
        return other

    def with_request(self, request):
        """A what-if copy with `request` inserted; this model is unchanged (research R6)."""
        other = self.copy()
        other.commit(request)
        return other

    # --- predictions (research R4) -----------------------------------------------

    def timeline(self, now, use_capacity=True):
        """Predicted times. A passenger who finds the elevator full (A3) keeps waiting and is
        served by a trip back after its queue; with use_capacity off, as if they had got in."""
        spec = self.spec
        mean = spec.boarding["mean"]
        t = max(self.time, now)
        floor = self.floor
        load = self.on_board_count()
        stops = self.queue.as_list()
        pickups = {}
        dropoffs = {}
        full = {}
        stop_times = []
        riding = []  # ids that are on board (exits take time)
        left_behind = []  # passengers predicted to find it full
        virtual = []  # their ids while use_capacity is off: dropoff recorded, no time
        for p in self.passengers:
            if p.status == ON_BOARD:
                pickups[p.request_id] = p.pickup_time if p.pickup_time is not None else self.time
                riding.append(p.request_id)

        for index, stop in enumerate(stops):
            t += self.motion.travel_time(abs(stop - floor)) + spec.door_open_s
            doors_open = t
            stop_times.append((stop, doors_open))
            leaving = _leaving_direction(stops, index)
            for p in self.passengers:
                if p.dst != stop:
                    continue
                if p.request_id in riding:
                    dropoffs[p.request_id] = doors_open
                    riding.remove(p.request_id)
                    t += mean
                    load = max(load - 1, 0)
                elif p.request_id in virtual:
                    dropoffs[p.request_id] = doors_open
                    virtual.remove(p.request_id)
            for p in self.passengers:
                if (p.status == WAITING and p.request_id not in pickups
                        and p.src == stop and p.direction == leaving):
                    pickups[p.request_id] = doors_open
                    if load >= spec.max_persons:
                        full[p.request_id] = True
                        if use_capacity:
                            left_behind.append(p)
                        else:
                            virtual.append(p.request_id)
                    else:
                        full[p.request_id] = False
                        riding.append(p.request_id)
                        t += mean
                        load += 1
            t += spec.door_close_s
            floor = stop

        for p in left_behind:
            pickup = t + self.motion.travel_time(abs(floor - p.src)) + spec.door_open_s
            pickups[p.request_id] = pickup
            dropoffs[p.request_id] = (pickup + mean + spec.door_close_s
                                      + self.motion.travel_time(abs(p.dst - p.src))
                                      + spec.door_open_s)

        return Timeline([p.request_id for p in self.passengers], pickups, dropoffs, full,
                        stop_times)


class _ModelBasedAllocator(Allocator):
    """Shared plumbing: one ElevatorModel per config elevator, in config order."""

    def __init__(self):
        self.models = None

    def on_config(self, config):
        self.models = [ElevatorModel(ElevatorSpec.from_dict(e))
                       for e in config["building"]["elevators"]]

    def on_state(self, state):
        for model in self._require_models():
            if model.spec.id == state["elevator_id"]:
                model.sync(state)
                return

    def _require_models(self):
        if self.models is None:
            raise RuntimeError("request or state received before the config")
        return self.models

    def _candidates(self, request):
        src, dst = request["src"], request["dst"]
        found = [m for m in self._require_models() if m.spec.serves(src) and m.spec.serves(dst)]
        if not found:
            raise ValueError("no elevator serves both floor " + str(src) + " and floor " + str(dst))
        return found


class NearestAllocator(_ModelBasedAllocator):
    """Baseline (A5): the serving elevator closest to src; ties by config order.
    Ignores capacity and delays to other passengers."""

    def on_request(self, request):
        best = None
        for model in self._candidates(request):
            distance = abs(model.floor - request["src"])
            if best is None or distance < best[0]:
                best = (distance, model)
        return best[1].spec.id


class DirectionalNearestAllocator(NearestAllocator):
    """Stronger baseline (A6): nearest among the elevators that are idle, or heading toward src
    in the passenger's direction; nearest of all if there is none."""

    def _candidates(self, request):
        found = NearestAllocator._candidates(self, request)
        return [m for m in found if self._suitable(m, request["src"], request["dst"])] or found

    @staticmethod
    def _suitable(model, src, dst):
        heading = model.queue.direction_from(model.floor)
        if heading == IDLE:
            return True
        if heading != (UP if dst > src else DOWN):
            return False
        return src >= model.floor if heading == UP else src <= model.floor


class LearnedDemand:
    """Where the recent requests came from (D26): each floor's share of the last `window_s`."""

    def __init__(self, window_s=300.0):
        self.window_s = window_s
        self.recent = []  # (time_s, src), oldest first

    def add(self, time_s, src):
        self.recent.append((time_s, src))

    def shares(self, now):
        """{floor: share of the requests in the window}; empty before any request."""
        self.recent = [r for r in self.recent if r[0] >= now - self.window_s]
        counts = {}
        for _, src in self.recent:
            counts[src] = counts.get(src, 0) + 1
        return {floor: count / len(self.recent) for floor, count in counts.items()}


def _arrival_s(model, floor, now):
    """Seconds until `model` could be at `floor`, after finishing its queue."""
    stops = model.timeline(now).stop_times()
    if not stops:
        return model.motion.travel_time(abs(floor - model.floor))
    last_floor, doors_open = stops[-1]
    return (doors_open + model.spec.door_close_s - now
            + model.motion.travel_time(abs(floor - last_floor)))


def expected_wait_s(models, shares, now):
    """Seconds until some elevator could reach the next request, averaged over `shares`."""
    total = 0.0
    for floor, share in shares.items():
        times = [_arrival_s(m, floor, now) for m in models if m.spec.serves(floor)]
        if times:
            total += share * min(times)
    return total


class SmartAllocator(_ModelBasedAllocator):
    """Marginal cost (A1) with gradual priority (A2), the wait of passengers left behind by a full
    elevator (A3) and tolerance ties in config order (A4).

    exclude_full (A3's first rule, off by default): never choose an elevator predicted full at the
    pickup while another has room, whatever it costs.

    prefer_restricted_s > 0 (D24, off by default): among the elevators within that many seconds
    of the cheapest, choose the one serving the fewest floors, keeping the flexible one free.

    learn_weight > 0 (D26, off by default): add that many times the change in the expected wait
    of the next request, predicted from where the recent requests came from.
    """

    def __init__(self, wait_scale=1200, tie_tolerance=0.01, use_priority=True, use_capacity=True,
                 prefer_restricted_s=0.0, learn_weight=0.0, exclude_full=False):
        _ModelBasedAllocator.__init__(self)
        self.learn_weight = learn_weight
        self.demand = LearnedDemand()
        self.prefer_restricted_s = prefer_restricted_s
        self.wait_scale = wait_scale
        self.tie_tolerance = tie_tolerance
        self.use_priority = use_priority
        self.use_capacity = use_capacity
        self.exclude_full = exclude_full
        self.cost = CostFunction(wait_scale, use_priority)
        self.last_decision = []

    def on_request(self, request):
        now = float(request["time_s"])
        rid = request["request_id"]
        results = []  # (elevator_id, marginal, full, model) in config order
        shares = {}
        if self.learn_weight > 0:
            shares = self.demand.shares(now)
            self.demand.add(now, request["src"])
            wait = expected_wait_s(self.models, shares, now)
        for model in self._candidates(request):
            before = self.cost.total(model.timeline(now, self.use_capacity), model.passengers)
            trial = model.with_request(request)
            timeline = trial.timeline(now, self.use_capacity)
            after = self.cost.total(timeline, trial.passengers)
            marginal = after - before
            if shares:
                others = [trial if m is model else m for m in self.models]
                marginal += self.learn_weight * (expected_wait_s(others, shares, now) - wait)
            results.append((model.spec.id, marginal, timeline.is_full_at_pickup(rid), model))
        self.last_decision = [(r[0], r[1], r[2]) for r in results]

        pool = results
        if self.exclude_full:
            pool = [r for r in results if not r[2]] or results
        lowest = min(r[1] for r in pool)
        if self.prefer_restricted_s > 0:
            limit = lowest + max(self.prefer_restricted_s, self.tie_tolerance)
            best = None
            # an elevator with room if there is one within the limit; config order breaks ties
            near = [r for r in pool if r[1] <= limit]
            for r in [r for r in near if not r[2]] or near:
                if best is None or len(r[3].spec.floors) < len(best[3].spec.floors):
                    best = r
            best[3].commit(request)
            return best[0]
        for r in pool:
            if r[1] <= lowest + self.tie_tolerance:
                r[3].commit(request)
                return r[0]


ALGORITHMS = {"smart": SmartAllocator, "nearest": NearestAllocator,
              "nearest-direction": DirectionalNearestAllocator}
