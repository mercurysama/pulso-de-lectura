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

    def progress(self, elapsed, focus_minutes, break_minutes, blocks=4, long_minutes=15):
        focus, rest, long_rest = focus_minutes * 60, break_minutes * 60, long_minutes * 60
        tick = self.paused_at if self.paused else elapsed
        pair = focus + rest
        cycle = pair * (blocks - 1) + focus + long_rest
        position = max(0, tick - self.origin) % cycle
        last_pair = pair * (blocks - 1)
        if position >= last_pair:
            position -= last_pair
            rest = long_rest
        else:
            position %= pair
        if position < focus:
            return (focus - position) / focus, False
        return (position - focus) / rest, True


def request_alarm(directory, sound):
    """Request a bounded local Android tone; no sound is the default."""
    from pathlib import Path
    from tempfile import NamedTemporaryFile

    markers = {"Suave": ".pulso-tone-soft", "Doble": ".pulso-tone-double"}
    if not directory or sound not in markers:
        return
    root = Path(directory)
    temp = None
    try:
        with NamedTemporaryFile(prefix=".pulso-tone-", dir=root, delete=False) as request:
            temp = Path(request.name)
        temp.replace(root / markers[sound])
    except OSError:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
