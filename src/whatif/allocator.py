"""ReassigningSmart: the smart algorithm, able to reconsider a waiting passenger (D24, R5)."""
from elevator_core.allocation import WAITING, SmartAllocator
from whatif.queue_ops import without_trip


class ReassigningSmart(SmartAllocator):
    def _find_waiting(self, request_id):
        for model in self._require_models():
            for p in model.passengers:
                if p.request_id == request_id:
                    return (model, p) if p.status == WAITING else None
        return None

    def reconsider(self, request_id, now, margin_s):
        """Move a waiting passenger to another elevator if that saves more than `margin_s`.

        The saving uses the same cost as the first decision (A1, A2): what the passenger costs
        on its elevator (with minus without) against the marginal cost elsewhere. Elevators
        predicted full cost the wait for their return (A3). On a move both models are
        updated the way the simulator updates the elevators. Returns the new elevator id or None.
        """
        found = self._find_waiting(request_id)
        if found is None:
            return None
        model, p = found
        request = {"request_id": p.request_id, "time_s": p.request_time, "src": p.src, "dst": p.dst}
        rest = [q for q in model.passengers if q is not p]
        without = model.copy()
        without.passengers = [q.copy() for q in rest]
        without.queue = without_trip(model.queue, p.src, p.dst,
                                     [(q.src, q.dst) for q in rest if q.status == WAITING],
                                     [q.dst for q in rest if q.status != WAITING])
        keep = (self.cost.total(model.timeline(now, self.use_capacity), model.passengers)
                - self.cost.total(without.timeline(now, self.use_capacity),
                                  without.passengers))
        best = None
        for other in self._candidates(request):
            if other is model:
                continue
            trial = other.with_request(request)
            timeline = trial.timeline(now, self.use_capacity)
            if self.exclude_full and timeline.is_full_at_pickup(request_id):
                continue
            cost = (self.cost.total(timeline, trial.passengers)
                    - self.cost.total(other.timeline(now, self.use_capacity),
                                      other.passengers))
            if best is None or cost < best[0]:
                best = (cost, other)
        if best is None or best[0] + margin_s >= keep:
            return None
        model.passengers = without.passengers
        model.queue = without.queue
        best[1].commit(request)
        return best[1].spec.id
