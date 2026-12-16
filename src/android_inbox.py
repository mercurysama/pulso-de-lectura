"""Consume Android's app-private, atomically staged external book files."""
import asyncio
import json
import os
from pathlib import Path
import shutil

MAX_BYTES = 35 * 1024 * 1024
ERRORS = {
    "too_large": "Para esta prueba elige un PDF de hasta 35 MB.",
    "unreadable": "No se pudo abrir el libro desde el explorador.",
}

def read_packet(packet):
    metadata = json.loads((packet / "document.json").read_text(encoding="utf-8"))
    if "error" in metadata:
        raise ValueError(ERRORS.get(metadata["error"], ERRORS["unreadable"]))
    payload = packet / "document.bin"
    if not payload.exists():
        payload = packet / "document.pdf"  # packet left by v0.2.1 during update
    with payload.open("rb") as stream:
        content = stream.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValueError(ERRORS["too_large"])
    extension = "epub" if metadata.get("format") == "epub" else "pdf"
    return metadata.get("name") or f"Documento.{extension}", content

async def drain_android_pdfs(root, handle_pdf, report_error):
    for packet in sorted(root.glob("ready-*"), key=lambda path: path.name):
        if not packet.is_dir():
            continue
        try:
            name, content = await asyncio.to_thread(read_packet, packet)
            await handle_pdf(name, content)
        except ValueError as exc:
            report_error(str(exc))
        except Exception:
            report_error(ERRORS["unreadable"])
        finally:
            await asyncio.to_thread(shutil.rmtree, packet, ignore_errors=True)

async def consume_android_pdfs(handle_pdf, report_error):
    directory = os.environ.get("FLET_APP_STORAGE_DATA")
    if not directory:
        return
    root = Path(directory) / "android_pdf_inbox"
    while True:
        await drain_android_pdfs(root, handle_pdf, report_error)
        await asyncio.sleep(1)
