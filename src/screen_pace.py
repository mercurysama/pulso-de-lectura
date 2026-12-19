"""Publish the full-screen estimate only after a forward reading transition."""
class ScreenPace:
    def __init__(self):
        self.reset()

    def discard(self):
        self.page = None
        self.elapsed = 0.0
        self.started = None
        self.entry_row = 0

    def reset(self):
        self.discard()
        self.last = (0, None)

    def sync(self, page, running, now, entry_row=0):
        if page is not self.page:
            self.discard()
            self.page = page
            self.entry_row = max(0, entry_row)
        if running and page is not None and self.started is None:
            self.started = now
        elif not running and self.started is not None:
            self.elapsed += max(0.0, now - self.started)
            self.started = None

    def complete(self, page, count_words, now):
        elapsed = self.elapsed + (max(0.0, now - self.started) if self.started is not None else 0.0)
        # Always replace the previous result on a forward transition. No
        # recorded contact is not evidence of the previous screen's pace.
        self.last = (0, None)
        count = sum(count_words(line) for line in page[self.entry_row:]) if page is self.page else 0
        if elapsed >= 0.1 and count > 0:
            self.last = (int(elapsed), round(count * 60 / elapsed))
        self.discard()
