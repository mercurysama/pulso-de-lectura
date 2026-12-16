"""Pure tap timing and foreground-session accounting."""
from dataclasses import dataclass, field
from typing import Hashable

TAP_WINDOW = 0.3
TAP_DISTANCE = 36


@dataclass(frozen=True)
class TapAction:
    count: int
    x: float
    y: float
    context: Hashable


@dataclass
class TapSequence:
    """Deliver any expired group before the adapter records a new context."""

    _count: int = 0
    _last: tuple[float, float, float, Hashable] | None = None
    _token: int = 0

    def cancel(self):
        self._count = 0
        self._last = None
        self._token += 1

    def _take(self):
        assert self._last is not None
        x, y, _, context = self._last
        action = TapAction(self._count, x, y, context)
        self.cancel()
        return action

    def flush_before(self, x, y, now):
        if self._last is not None:
            last_x, last_y, last_time, _ = self._last
            if (now - last_time >= TAP_WINDOW or
                    (x - last_x) ** 2 + (y - last_y) ** 2 > TAP_DISTANCE ** 2):
                return self._take()
        return None

    def add(self, x, y, now, context):
        self._last = (x, y, now, context)
        self._count += 1
        self._token += 1
        if self._count == 3:
            return self._take(), None
        return None, self._token

    def settle(self, token):
        if token == self._token and self._last is not None:
            return self._take()
        return None


@dataclass
class SessionClock:
    elapsed: float = field(default=0.0, init=False)
    started: float | None = field(default=None, init=False)

    def reset(self):
        self.elapsed, self.started = 0.0, None

    def sync(self, running, now):
        if running and self.started is None:
            self.started = now
        elif not running and self.started is not None:
            self.elapsed += now - self.started
            self.started = None

    def seconds(self, now):
        return int(self.elapsed + (now - self.started if self.started is not None else 0))
