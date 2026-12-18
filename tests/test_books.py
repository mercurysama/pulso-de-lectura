import asyncio
import tempfile
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
import flet as ft
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from books import Reading, Library, pdf_text
from main import main
from reader import last_line_finger_y

def sample_pdf(lines):
    writer = PdfWriter()
    for page_lines in lines:
        page = writer.add_blank_page(width=500, height=500)
        font = DictionaryObject({NameObject("/Type"):NameObject("/Font"),
                                 NameObject("/Subtype"):NameObject("/Type1"),
                                 NameObject("/BaseFont"):NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})})
        page_stream = DecodedStreamObject()
        page_stream.set_data(("BT /F1 12 Tf 30 470 Td " + " ".join(f"({line}) Tj 0 -20 Td" for line in page_lines)+" ET").encode("latin1"))
        page[NameObject("/Contents")] = writer._add_object(page_stream)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()

class TestBooks(unittest.TestCase):
    def test_mislabeled_packages_do_not_import_as_books(self):
        from zipfile import ZipFile
        for inner in ("word/document.xml", "AndroidManifest.xml"):
            packaged = BytesIO()
            with ZipFile(packaged, "w") as archive:
                archive.writestr(inner, "<notabook/>")
            library = Library()
            for suffix in ("pdf", "epub"):
                with self.assertRaises(ValueError):
                    library.add(f"mislabeled.{suffix}", packaged.getvalue())
            self.assertFalse(library.books)

    def test_extract_body_and_repeated_page_edges(self):
        data = sample_pdf([["Cabecera", "Primera pregunta.", "1"], ["Cabecera","Ultima respuesta.","2"]])
        self.assertEqual(pdf_text(data),"Primera pregunta.\n\nUltima respuesta.")
        with tempfile.TemporaryDirectory() as temp:
            library = Library(temp)
            key = library.add("Prueba.pdf",data)
            stored = Library(temp).books[key]
            self.assertEqual(stored["title"],"Prueba")
            self.assertEqual(stored["pdf_pages"],2)
            self.assertEqual(stored["document_words"],4)

    def test_reimport_backfills_stats_without_overwriting_progress(self):
        data = sample_pdf([["Primera página."],[],["Última página."]])
        library = Library()
        key = library.add("Prueba.pdf", data)
        entry = library.books[key]
        entry.pop("pdf_pages")
        entry.pop("document_words")
        entry.update(words=2,seconds=8,page=1,finished=True)
        self.assertEqual(dict(Reading(entry).stats())["Páginas del PDF"],"No disponible")
        self.assertEqual(library.add("Prueba.pdf",data),key)
        self.assertEqual(dict(Reading(entry).stats()),{
            "Páginas del PDF":"3","Palabras del documento":"4","Palabras/minuto (est.)":"15",
            "Tiempo activo":"0 min 08 s","Palabras medidas":"2",
        })
        self.assertTrue(entry["finished"])
        self.assertEqual(entry["page"],1)
    def test_no_ocr(self):
        with self.assertRaisesRegex(ValueError,"texto seleccionable"):
            pdf_text(sample_pdf([[]]))
    def test_estimate_excludes_repeats_jumps_and_idle(self):
        r = Reading({})
        for row,n,t in [(0,7,0),(1,6,2),(6,9,4),(6,9,8),(7,6,26),(None,0,27),(0,7,30),(None,0,32)]:
            r.observe(row,n,t)
        self.assertEqual((r.words,r.seconds),(13,3))
        self.assertIn("260 ppm",r.summary())
    def test_catalog_picker_reader_summary_and_return(self):
        data = sample_pdf([["Este es el texto final."]])
        page = SimpleNamespace(width=360,height=640,services=[],add=lambda root: setattr(page,"root",root),run_task=lambda fn: None)
        with patch.object(ft.SafeArea,"update"), patch.object(ft.FilePicker,"pick_files", return_value=[SimpleNamespace(bytes=data, size=len(data), name="Uno.pdf")]):
            main(page)
            button = page.root.content.controls[-1].content
            self.assertIsInstance(button,ft.FloatingActionButton)
            self.assertEqual(button.tooltip,"Abrir PDF o EPUB")
            asyncio.run(button.on_click(None))
            gesture = page.root.content
            lines = gesture.content.controls[0].content.shapes
            self.assertEqual([line.value for line in lines],["Este es el texto final."])
            gesture.on_pan_update(SimpleNamespace(local_position=ft.Offset(120,639)))
            gesture.on_pan_end(None)
            self.assertFalse(gesture.content.controls[-1].visible)
            gesture.on_pan_update(SimpleNamespace(local_position=ft.Offset(120,last_line_finger_y(len(lines)))))
            gesture.on_pan_end(None)
            footer = gesture.content.controls[-1]
            self.assertTrue(footer.visible)
            self.assertEqual(len(footer.content.controls[1].controls[0].controls),5)
            self.assertEqual(footer.content.controls[1].controls[0].controls[0].value,"Páginas del PDF: 1")
            footer.content.controls[-1].on_click(None)
            self.assertEqual(page.root.content.controls[0].content.controls[0].controls[0].controls[1].value, "Biblioteca")
