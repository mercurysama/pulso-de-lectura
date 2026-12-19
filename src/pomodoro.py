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
        self.resting = False
        self.completed_blocks = 0
        self.waiting = False

    def toggle(self, elapsed, blocks=4):
        if self.waiting:
            if self.resting:
                if self.completed_blocks >= blocks:
                    self.completed_blocks = 0
            else:
                self.completed_blocks += 1
            self.resting = not self.resting
            self.origin = elapsed
            self.waiting = False
        elif self.paused:
            self.origin += max(0, elapsed - self.paused_at)
            self.paused_at = None
        else:
            self.paused_at = elapsed

    def progress(self, elapsed, focus_minutes, break_minutes, blocks=4, long_minutes=15):
        phase_minutes = focus_minutes
        if self.resting:
            phase_minutes = long_minutes if self.completed_blocks >= blocks else break_minutes
        tick = self.paused_at if self.paused else elapsed
        fraction = min(1, max(0, tick - self.origin) / (phase_minutes * 60))
        if fraction == 1:
            self.waiting = True
        if self.waiting:
            fraction = 1
        return (fraction if self.resting else 1 - fraction), self.resting


def request_alarm(directory, sound):
    """Preview an allowed local Android tone without vibrating."""
    markers = {"Suave": ".pulso-tone-soft", "Doble": ".pulso-tone-double"}
    return _request_feedback(directory, markers.get(sound))


def request_transition(directory, sound):
    """Vibrate on every phase change, with an optional user-selected tone."""
    markers = {"Suave": ".pulso-phase-soft", "Doble": ".pulso-phase-double"}
    return _request_feedback(directory, markers.get(sound, ".pulso-phase"))


def _request_feedback(directory, marker):
    from pathlib import Path
    from tempfile import NamedTemporaryFile

    if not directory or not marker:
        return False
    root = Path(directory)
    temp = None
    try:
        with NamedTemporaryFile(prefix=".pulso-tone-", dir=root, delete=False) as request:
            temp = Path(request.name)
        temp.replace(root / marker)
        return True
    except OSError:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
        return False
