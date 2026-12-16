from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from books import Library, Reading
from epub_reader import extract_epub


def sample_epub(title="El mapa de Lucía", layout="", extra=None):
    out = BytesIO()
    with ZipFile(out, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("OEBPS/book.opf", f'''<?xml version="1.0" encoding="utf-8"?>
<package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="book-id">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="book-id">urn:uuid:a49c7c44-3b19-43cb-84ef-f5f210ce1d89</dc:identifier><dc:title>{title}</dc:title><dc:language>es</dc:language><meta property="dcterms:modified">2026-12-16T00:00:00Z</meta>{layout}</metadata>
<manifest><item id="two" href="cap%202.xhtml" media-type="application/xhtml+xml"/><item id="one" href="cap1.xhtml" media-type="application/xhtml+xml"/><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/></manifest>
<spine><itemref idref="one"/><itemref idref="two"/></spine></package>''')
        z.writestr("OEBPS/nav.xhtml", '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Índice</title></head><body><nav epub:type="toc"><ol><li><a href="cap1.xhtml">La ventana</a></li><li><a href="cap%202.xhtml">El horizonte</a></li></ol></nav></body></html>')
        for file, chapter, para in [
            ("cap1.xhtml", "La ventana", "Lucía dibujó una línea azul en un papel doblado. Era el río que veía desde la ventana. Antes de salir, añadió tres árboles y un punto rojo junto al puente."),
            ("cap 2.xhtml", "El horizonte", "El mapa no decía cuánto faltaba para llegar. Lucía miró el río, cerró el papel y caminó hasta el puente. Del otro lado encontró exactamente lo que buscaba: un sitio para empezar otro mapa."),
        ]:
            z.writestr(f"OEBPS/{file}", f'<html xmlns="http://www.w3.org/1999/xhtml" lang="es"><head><title>Título oculto</title></head><body><h1>{chapter}</h1><p>{para}</p></body></html>')
        if extra:
            z.writestr(*extra)
    return out.getvalue()


class EpubTest(unittest.TestCase):
    def test_metadata_spine_and_sections(self):
        title, body, count = extract_epub(sample_epub())
        self.assertEqual((title, count), ("El mapa de Lucía", 2))
        self.assertLess(body.index("La ventana"), body.index("El horizonte"))
        self.assertNotIn("Título oculto", body)
        self.assertNotIn("Índice", body)

    def test_drm_and_fixed_layout(self):
        with self.assertRaisesRegex(ValueError, "DRM"):
            extract_epub(sample_epub(extra=("META-INF/encryption.xml", '<e><EncryptionMethod Algorithm="drm"/></e>')))
        with self.assertRaisesRegex(ValueError, "diseño fijo"):
            extract_epub(sample_epub(layout='<meta property="rendition:layout">pre-paginated</meta>'))
        with self.assertRaisesRegex(ValueError, "dañado"):
            extract_epub(b"PK invalid")

    def test_history_persists_and_legacy_entries_remain(self):
        with TemporaryDirectory() as d:
            lib = Library(d)
            lib.books.update({"old1": {"title": "Primero"}, "old2": {"title": "Segundo"}})
            a = lib.add("uno.epub", sample_epub())
            b = lib.add("dos.epub", sample_epub("Otro libro"))
            self.assertEqual([i[0] for i in lib.ordered_items()], [b, a, "old2", "old1"])
            lib.mark_opened(b)
            lib.mark_opened(a)
            restored = Library(d)
            self.assertEqual([i[0] for i in restored.ordered_items()], [a, b, "old2", "old1"])
            self.assertEqual(Reading(restored.books[a]).stats()[0], ("Secciones del EPUB", "2"))
            self.assertEqual(restored.add("copia.epub", sample_epub()), a)

if __name__ == "__main__":
    unittest.main()
