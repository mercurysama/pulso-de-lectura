"""Pomodoro phase state, independent of foreground reading statistics."""
import json
import time
from pathlib import Path
from tempfile import NamedTemporaryFile

CUES = ("lectura", "descanso", "sesion")


def timer_clock():
    # Android/Linux BOOTTIME, like Android elapsedRealtime, includes suspend.
    if hasattr(time, "CLOCK_BOOTTIME"):
        return time.clock_gettime(time.CLOCK_BOOTTIME)
    return time.monotonic()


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
        self.revision = getattr(self, "revision", 0) + 1

    def toggle(self, elapsed, blocks=4):
        self.revision += 1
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

    def deadline(self, focus_minutes, break_minutes, blocks=4, long_minutes=15):
        minutes = focus_minutes
        if self.resting:
            minutes = long_minutes if self.completed_blocks >= blocks else break_minutes
        return self.origin + minutes * 60

    def cue(self, blocks):
        if not self.resting:
            return "lectura"
        return "sesion" if self.completed_blocks >= blocks else "descanso"

    def progress(self, elapsed, focus_minutes, break_minutes, blocks=4, long_minutes=15):
        duration = self.deadline(focus_minutes, break_minutes, blocks, long_minutes) - self.origin
        tick = self.paused_at if self.paused else elapsed
        fraction = min(1, max(0, tick - self.origin) / duration)
        if fraction == 1:
            self.waiting = True
        if self.waiting:
            fraction = 1
        return (fraction if self.resting else 1 - fraction), self.resting


def request_alarm(directory, cue):
    """Preview one allow-listed local Android cue without vibrating."""
    return cue in CUES and _request(directory, ".pulso-pomodoro-preview", {"cue": cue})


def request_schedule(directory, token=None, deadline=None, cue=None, sound=False):
    """Schedule one native cue, or cancel it by omitting the token."""
    if token is None:
        return _request(directory, ".pulso-pomodoro-schedule", {})
    if cue not in CUES:
        return False
    return _request(directory, ".pulso-pomodoro-schedule",
                    dict(token=token, due=round(deadline * 1000), cue=cue, sound=bool(sound)))


def _request(directory, marker, payload):
    if not directory:
        return False
    root = Path(directory)
    temp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", prefix=".pulso-pomodoro-", dir=root,
                                delete=False) as request:
            temp = Path(request.name)
            json.dump(payload, request)
        temp.replace(root / marker)
        return True
    except OSError:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
        return False
