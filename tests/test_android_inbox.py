import json
import tempfile
import unittest
from pathlib import Path

from android_inbox import drain_android_pdfs


class AndroidInboxTest(unittest.IsolatedAsyncioTestCase):
    async def test_only_finished_packet_imported_and_removed(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            incomplete = root / "tmp-a"
            incomplete.mkdir()
            ready = root / "ready-b"
            incomplete.rename(ready)
            (ready / "document.json").write_text(json.dumps({"name": "Lección.pdf"}), encoding="utf-8")
            (ready / "document.pdf").write_bytes(b"%PDF-1.7")
            incomplete.mkdir()
            opened, errors = [], []

            async def handle(name, data):
                opened.append((name, data))

            await drain_android_pdfs(root, handle, errors.append)
            self.assertEqual(opened, [("Lección.pdf", b"%PDF-1.7")])
            self.assertEqual(errors, [])
            self.assertTrue(incomplete.exists())
            self.assertFalse(ready.exists())

    async def test_read_failure_is_reported_and_packet_removed(self):
        with tempfile.TemporaryDirectory() as work:
            ready = Path(work) / "ready-a"
            ready.mkdir()
            (ready / "document.json").write_text(json.dumps({"error": "unreadable"}), encoding="utf-8")
            errors = []

            async def handle(*_):
                self.fail("a failed packet must not reach the PDF parser")

            await drain_android_pdfs(Path(work), handle, errors.append)
            self.assertEqual(errors, ["No se pudo abrir el libro desde el explorador."])
            self.assertFalse(ready.exists())

    async def test_epub_packet_uses_generic_payload_and_extension(self):
        with tempfile.TemporaryDirectory() as work:
            ready = Path(work) / "ready-epub"
            ready.mkdir()
            (ready / "document.json").write_text(json.dumps({"format": "epub"}), encoding="utf-8")
            (ready / "document.bin").write_bytes(b"PK\x03\x04sample")
            opened, errors = [], []

            async def handle(name, data):
                opened.append((name, data))

            await drain_android_pdfs(Path(work), handle, errors.append)
            self.assertEqual(opened, [("Documento.epub", b"PK\x03\x04sample")])
            self.assertFalse(errors)
            self.assertFalse(ready.exists())
