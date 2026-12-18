"""Coordinate document selection and ingestion without depending on the UI toolkit."""
import asyncio
from pathlib import Path
from tempfile import NamedTemporaryFile

from android_inbox import MAX_BYTES

TOO_LARGE = "Para esta prueba elige un PDF o EPUB de hasta 35 MB."


def has_pending_document(storage):
    """Only completed Android inbox packets take precedence on startup."""
    return bool(storage and any(
        packet.is_dir() for packet in (Path(storage) / "android_pdf_inbox").glob("ready-*")
    ))


def request_android_document_picker(storage):
    """Publish an atomic request for the foreground Android activity."""
    root = Path(storage)
    with NamedTemporaryFile(dir=root, prefix=".pulso-pick-", delete=False) as request:
        temp = Path(request.name)
    try:
        temp.replace(root / ".pulso-pick-book")
    finally:
        temp.unlink(missing_ok=True)


class DocumentIntake:
    """Share one import lock between the picker and external Android requests."""

    def __init__(self, add_book, open_book, report_error):
        self._add_book = add_book
        self._open_book = open_book
        self._report_error = report_error
        self._lock = asyncio.Lock()

    async def handle_document(self, name, data):
        try:
            if len(data) > MAX_BYTES:
                raise ValueError(TOO_LARGE)
            if Path(name).suffix.lower() not in ("", ".pdf", ".epub"):
                raise ValueError("Elige un archivo PDF o EPUB.")
            async with self._lock:
                key = await asyncio.to_thread(self._add_book, name, data)
                self._open_book(key)
        except Exception as exc:
            self._report_error(exc)
            return False
        return True

    async def from_picker(self, pick_book):
        """Honor cancellation and keep picker errors on the original UI callback."""
        try:
            files = await pick_book()
            if not files:
                return
            file = files[0]
            if file.size > MAX_BYTES:
                raise ValueError(TOO_LARGE)
            data = bytes(file.bytes) if file.bytes else await asyncio.to_thread(Path(file.path).read_bytes)
            await self.handle_document(file.name, data)
        except Exception as exc:
            self._report_error(exc)
