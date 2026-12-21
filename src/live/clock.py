"""LiveClock: simulated time = wall time x speed, held while paused or while waiting for the
algorithm, without jumps (013 research R4). No pygame."""
import time

NAP_S = 0.005  # wall seconds between checks while waiting for an event's time


class LiveClock:
    def __init__(self, speed, wall=time.monotonic):
        self.wall = wall
        self.speed = speed
        self._base = 0.0  # simulated time at _wall_base
        self._wall_base = wall()
        self.held = False  # waiting for the algorithm
        self.paused = False  # the user pressed space

    def _running(self):
        return not (self.held or self.paused)

    def now(self):
        if not self._running():
            return self._base
        return self._base + (self.wall() - self._wall_base) * self.speed

    def _rebase(self, sim_time):
        self._base, self._wall_base = sim_time, self.wall()

    def hold_at(self, sim_time):
        """Freeze at `sim_time` (the event's own time) until release()."""
        self._rebase(sim_time)
        self.held = True

    def release(self):
        self._rebase(self.now())
        self.held = False
        self._wall_base = self.wall()

    def pause(self):
        self._rebase(self.now())
        self.paused = True

    def resume(self):
        self.paused = False
        self._wall_base = self.wall()

    def toggle(self):
        self.resume() if self.paused else self.pause()

    def set_speed(self, speed):
        self._rebase(self.now())
        self.speed = speed

    def wait_until(self, sim_time, sleep=time.sleep, stopped=lambda: False):
        """Sleep until now() >= sim_time; False if `stopped()` became true first."""
        while self.now() < sim_time:
            if stopped():
                return False
            remaining = (sim_time - self.now()) / self.speed if self._running() else NAP_S
            sleep(max(0.0, min(NAP_S * 4, remaining)) or NAP_S)
        return not stopped()
