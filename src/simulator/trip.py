"""Trip: one request while the simulator handles it (D19, data-model.md Trip)."""
from elevator_core.rules import DOWN, UP

WAITING = "waiting"
ON_BOARD = "on_board"
DONE = "done"
RETRIED = "retried"
FAILED = "failed"


class Trip:
    def __init__(self, request_id, original_id, attempt, src, dst, request_time):
        self.request_id = request_id
        self.original_id = original_id
        self.attempt = attempt
        self.src = src
        self.dst = dst
        self.request_time = request_time
        self.direction = UP if dst > src else DOWN
        self.boarding_time = None
        self.status = WAITING
        self.elevator_id = None

    @classmethod
    def from_request(cls, request):
        return cls(request["request_id"], request["request_id"], 1, request["src"],
                   request["dst"], float(request["time_s"]))

    def as_request(self):
        """The contract Request message for this attempt."""
        return {"request_id": self.request_id, "time_s": self.request_time,
                "src": self.src, "dst": self.dst}

    def make_retry(self, now):
        """The next attempt after a full arrival: R5 -> R5-2 -> R5-3 (D4)."""
        attempt = self.attempt + 1
        return Trip("%s-%d" % (self.original_id, attempt), self.original_id, attempt,
                    self.src, self.dst, now)

    def __repr__(self):
        return "Trip(%s %d->%d %s)" % (self.request_id, self.src, self.dst, self.status)
