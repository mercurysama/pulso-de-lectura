import asyncio
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from document_intake import DocumentIntake, MAX_BYTES, TOO_LARGE, has_pending_document, request_android_document_picker


class IntakeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.events = []
        self.errors = []
        def add(name, data):
            self.events.append(("add", name, data))
            return name
        self.intake = DocumentIntake(
            add, lambda key: self.events.append(("open", key)), self.errors.append
        )

    async def test_picker_cancel_does_not_open_or_report(self):
        await self.intake.from_picker(AsyncMock(return_value=[]))
        self.assertEqual((self.events, self.errors), ([], []))

    async def test_picker_read_modes_and_success(self):
        with tempfile.TemporaryDirectory() as d:
            local = Path(d) / "b.epub"
            local.write_bytes(b"local EPUB")
            for file in (
                SimpleNamespace(name="a.pdf", size=3, bytes=bytearray(b"pdf"), path=None),
                SimpleNamespace(name="b.epub", size=10, bytes=None, path=local),
            ):
                await self.intake.from_picker(AsyncMock(return_value=[file]))
        self.assertEqual(self.events, [
            ("add", "a.pdf", b"pdf"), ("open", "a.pdf"),
            ("add", "b.epub", b"local EPUB"), ("open", "b.epub"),
        ])
        self.assertEqual(self.errors, [])

    async def test_over_limit_and_read_error_do_not_invoke_parser(self):
        async def pick(file):
            return [file]
        await self.intake.from_picker(lambda: pick(SimpleNamespace(size=MAX_BYTES + 1)))
        self.assertFalse(await self.intake.handle_document(
            "large.epub", SimpleNamespaceBytes(MAX_BYTES + 1)
        ))
        await self.intake.from_picker(lambda: pick(SimpleNamespace(name="gone.pdf", size=1, bytes=None, path=None)))
        self.assertEqual(self.events, [])
        self.assertEqual([str(e) for e in self.errors[:2]], [TOO_LARGE, TOO_LARGE])
        self.assertIsInstance(self.errors[-1], TypeError)

    async def test_native_and_picker_share_lock(self):
        await asyncio.gather(
            self.intake.handle_document("native.pdf", b"native"),
            self.intake.from_picker(AsyncMock(return_value=[
                SimpleNamespace(name="picker.epub", size=6, bytes=b"picker"),
            ])),
        )
        self.assertEqual([e[0] for e in self.events], ["add", "open", "add", "open"])
        self.assertEqual({self.events[0][1], self.events[2][1]}, {"native.pdf", "picker.epub"})

    async def test_parser_error_reports_without_opening(self):
        error = ValueError("EPUB dañado")
        def fail(*_):
            raise error
        intake = DocumentIntake(fail, self.events.append, self.errors.append)
        self.assertFalse(await intake.handle_document("bad.epub", b"malformed"))
        self.assertEqual(self.errors, [error])
        self.assertEqual(self.events, [])

    async def test_rejects_other_extensions_before_parsing(self):
        for name in ("archivo.docx", "app.APK"):
            self.assertFalse(await self.intake.handle_document(name, b"PK"))
        self.assertEqual(self.events, [])
        self.assertEqual(len(self.errors), 2)

    def test_native_picker_request_has_only_atomic_marker(self):
        with tempfile.TemporaryDirectory() as d:
            request_android_document_picker(d)
            request_android_document_picker(d)
            self.assertEqual(list(Path(d).iterdir()), [Path(d) / ".pulso-pick-book"])

    def test_pending_only_counts_ready_directories(self):
        self.assertFalse(has_pending_document(None))
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "android_pdf_inbox"
            self.assertFalse(has_pending_document(d))
            root.mkdir()
            (root / "tmp-a").mkdir()
            (root / "ready-not-directory").touch()
            self.assertFalse(has_pending_document(d))
            (root / "ready-b").mkdir()
            self.assertTrue(has_pending_document(d))


class SimpleNamespaceBytes:
    def __init__(self, size):
        self.size = size

    def __len__(self):
        return self.size
