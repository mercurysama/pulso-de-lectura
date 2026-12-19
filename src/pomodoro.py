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


def locked_snapshot(timer, run, settings, sound):
    focus, short, blocks, long = settings
    return dict(run=run, revision=timer.revision, origin_ms=round(timer.origin * 1000),
                paused_at_ms=None if not timer.paused else round(timer.paused_at * 1000),
                resting=timer.resting, completed_blocks=timer.completed_blocks,
                focus_minutes=focus, break_minutes=short, focus_blocks=blocks,
                long_break_minutes=long, sound=bool(sound), waiting=timer.waiting)


def restore_locked(timer, phase, run, now, blocks):
    """Resume only a valid phase from the authorized handoff in this run."""
    if not isinstance(phase, dict) or phase.get("run") != run:
        return False
    revision, origin, paused, completed = (phase.get(k) for k in (
        "revision", "origin_ms", "paused_at_ms", "completed_blocks"))
    rest, waiting = phase.get("resting"), phase.get("waiting", False)
    if (type(revision) is not int or not timer.revision <= revision <= timer.revision + 100_000
            or type(origin) is not int or not 0 <= origin <= round(now * 1000)
            or (paused is not None and (type(paused) is not int or not origin <= paused <= round(now * 1000)))
            or type(completed) is not int or not 0 <= completed <= blocks
            or type(rest) is not bool or type(waiting) is not bool or (waiting and paused is not None)):
        return False
    timer.revision, timer.origin = revision, origin / 1000
    timer.paused_at = paused / 1000 if paused is not None else None
    timer.completed_blocks, timer.resting, timer.waiting = completed, rest, waiting
    return True


def request_alarm(directory, cue):
    """Preview one allow-listed local Android cue without vibrating."""
    return cue in CUES and _request(directory, ".pulso-pomodoro-preview", {"cue": cue})


def request_schedule(directory, token=None, deadline=None, cue=None, sound=False, *, fire=False):
    """Schedule one native cue, or cancel it by omitting the token."""
    if token is None:
        return _request(directory, ".pulso-pomodoro-schedule", {})
    if cue not in CUES:
        return False
    payload = dict(token=token, due=round(deadline * 1000), cue=cue, sound=bool(sound))
    if fire:
        payload["fire"] = True
    return _request(directory, ".pulso-pomodoro-schedule", payload)


def delivery_ack(directory, token):
    if directory:
        try:
            ack = json.loads((Path(directory) / ".pulso-pomodoro-delivery").read_text(encoding="utf-8"))
            if isinstance(ack, dict) and ack.get("token") == token:
                return ack
        except (OSError, ValueError):
            pass
    return {}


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
