"""Playback state: play / pause / speed / seek (research R3). No pygame."""

SPEEDS = (0.5, 1, 2, 5, 10, 20, 50, 100)


class ReplayController:
    def __init__(self, duration, speed=10):
        if speed not in SPEEDS:
            raise ValueError("speed must be one of %s" % ", ".join("%g" % s for s in SPEEDS))
        self.duration = duration
        self.speed = speed
        self.t = 0.0
        self.playing = False

    def tick(self, real_dt):
        """Advance by real_dt seconds of wall time; returns the replay time."""
        if self.playing:
            self.seek(self.t + real_dt * self.speed)
            if self.t >= self.duration:
                self.playing = False
        return self.t

    def play(self):
        if self.t >= self.duration:
            self.t = 0.0
        self.playing = True

    def pause(self):
        self.playing = False

    def toggle(self):
        self.pause() if self.playing else self.play()

    def _step(self, direction):
        i = SPEEDS.index(self.speed) + direction
        self.speed = SPEEDS[max(0, min(len(SPEEDS) - 1, i))]

    def faster(self):
        self._step(1)

    def slower(self):
        self._step(-1)

    def seek(self, t):
        self.t = max(0.0, min(self.duration, float(t)))

    def seek_fraction(self, fraction):
        self.seek(fraction * self.duration)

    def jump(self, delta):
        self.seek(self.t + delta)

    def restart(self):
        self.seek(0.0)
