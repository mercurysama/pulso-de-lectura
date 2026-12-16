"""Pomodoro phase and progress derived from the foreground session clock."""


class Pomodoro:
    def __init__(self):
        self.reset()

    def reset(self, elapsed=0):
        self.origin = elapsed

    def progress(self, elapsed, focus_minutes, break_minutes):
        focus, rest = focus_minutes * 60, break_minutes * 60
        position = max(0, elapsed - self.origin) % (focus + rest)
        if position < focus:
            return (focus - position) / focus, False
        return (focus + rest - position) / rest, True
