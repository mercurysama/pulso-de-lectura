"""App-private requests shared by Flet and the normal Android reader."""
from pathlib import Path
from uuid import uuid4


def request_orientation(directory):
    if directory:
        root = Path(directory)
        tmp = root / ".pulso-orientation.tmp"
        try:
            tmp.write_text("", encoding="ascii")
            tmp.replace(root / ".pulso-orientation")
        except OSError:
            pass


class AndroidReaderGestures:
    def __init__(self, directory):
        self.root = Path(directory) if directory else None
        self.token = None

    def set_enabled(self, enabled):
        if self.root is None:
            return
        marker = self.root / ".pulso-reader-gestures"
        try:
            if not enabled:
                if self.token is not None:
                    marker.unlink(missing_ok=True)
                self.token = None
            elif self.token is None or not marker.is_file():
                self.token = uuid4().hex
                tmp = self.root / ".pulso-reader-gestures.tmp"
                tmp.write_text(self.token, encoding="ascii")
                tmp.replace(marker)
        except OSError:
            self.token = None

    def take_catalog(self):
        if self.root is None:
            return False
        request = self.root / ".pulso-reader-catalog"
        try:
            token = request.read_text(encoding="ascii")
            request.unlink(missing_ok=True)
            return self.token is not None and token == self.token
        except (OSError, UnicodeError):
            return False
