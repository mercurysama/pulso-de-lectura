"""Publish the full-screen estimate only after a forward reading transition."""
class ScreenPace:
    def __init__(self):
        self.reset()

    def discard(self):
        self.page = None
        self.elapsed = 0.0
        self.started = None

    def reset(self):
        self.discard()
        self.last = (0, None)

    def sync(self, page, running, now):
        if page is not self.page:
            self.discard()
            self.page = page
        if running and page is not None and self.started is None:
            self.started = now
        elif not running and self.started is not None:
            self.elapsed += max(0.0, now - self.started)
            self.started = None

    def complete(self, words, now):
        elapsed = self.elapsed + (max(0.0, now - self.started) if self.started is not None else 0.0)
        # Always replace the previous result on a forward transition. No
        # recorded contact is not evidence of the previous screen's pace.
        self.last = (0, None)
        if self.page is not None and elapsed >= 0.1 and words > 0:
            self.last = (int(elapsed), round(words * 60 / elapsed))
        self.discard()
