"""Pomodoro phase and progress driven by the foreground session clock."""


class Pomodoro:
    def __init__(self):
        self.reset()

    @property
    def paused(self):
        return self.paused_at is not None

    def reset(self, elapsed=0):
        self.origin = elapsed
        self.paused_at = None

    def toggle(self, elapsed):
        if self.paused:
            self.origin += max(0, elapsed - self.paused_at)
            self.paused_at = None
        else:
            self.paused_at = elapsed

    def progress(self, elapsed, focus_minutes, break_minutes):
        focus, rest = focus_minutes * 60, break_minutes * 60
        tick = self.paused_at if self.paused else elapsed
        position = max(0, tick - self.origin) % (focus + rest)
        if position < focus:
            return (focus - position) / focus, False
        return (position - focus) / rest, True
