from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile

from books import Library, extract_pdf
from epub_reader import extract_epub
from reader import Heading, paginate, resolve_chapter, text_units
from test_books import sample_pdf
from test_epub import sample_epub


def epub_with(replacements):
    output = BytesIO()
    with ZipFile(BytesIO(sample_epub())) as source, ZipFile(output, "w") as dest:
        for name in source.namelist():
            dest.writestr(name, replacements.pop(name, source.read(name)))
        for name, contents in replacements.items():
            dest.writestr(name, contents)
    return output.getvalue()


class ChapterIndexTest(TestCase):
    def test_epub_index_reflow_bold_and_no_duplicate_title(self):
        _, text, _, toc = extract_epub(sample_epub(), with_toc=True)
        self.assertEqual([title for title, _ in toc], ["La ventana", "El horizonte"])
        for width in (210, 390):
            pages = paginate(text, width, 300, chapters=toc)
            rows = [line for page in pages for line in page]
            i, row = resolve_chapter(pages, toc[1][1])
            self.assertEqual(pages[i][row], "El horizonte")
            self.assertIsInstance(pages[i][row], Heading)
            self.assertEqual(rows.count("El horizonte"), 1)
            self.assertEqual(rows[rows.index("El horizonte") - 1], "")
            self.assertEqual(sum(map(text_units, rows)), text_units(text))

    def test_same_file_fragment_targets_and_skip_unresolvable(self):
        book = epub_with({
            "OEBPS/nav.xhtml": """<!DOCTYPE html><html xmlns:epub="http://www.idpf.org/2007/ops"><nav epub:type="toc">
             <a href="cap1.xhtml#one">Primero</a><a href="cap1.xhtml#two">Segundo</a>
             <a href="cap1.xhtml#missing">No existe</a></nav></html>""",
            "OEBPS/cap1.xhtml": '<body><h1 id="one">Primero</h1><p>Texto.</p><h1 id="two">Segundo</h1><p>Texto.</p></body>',
        })
        _, _, _, toc = extract_epub(book, with_toc=True)
        self.assertEqual(toc, [["Primero", 0], ["Segundo", 13]])

    def test_epub2_ncx_resolves_when_epub3_toc_missing(self):
        with ZipFile(BytesIO(sample_epub())) as z:
            opf = z.read("OEBPS/book.opf").decode().replace("<spine>", '<spine toc="toc">').replace(
                "</manifest>", '<item id="toc" href="toc.ncx" media-type="application/x-dtbncx+xml"/></manifest>')
        _, _, _, toc = extract_epub(epub_with({
            "OEBPS/book.opf": opf, "OEBPS/nav.xhtml": "<html/>",
            "OEBPS/toc.ncx": """<ncx><navMap><navPoint><navLabel><text>Horizonte</text></navLabel>
                            <content src="cap%202.xhtml"/></navPoint></navMap></ncx>""",
        }), with_toc=True)
        self.assertEqual([title for title,_ in toc], ["Horizonte"])

    def test_pdf_outline_and_legacy_reimport(self):
        from pypdf import PdfReader, PdfWriter
        writer = PdfWriter()
        writer.append_pages_from_reader(PdfReader(BytesIO(sample_pdf([["Texto A."], ["Texto B."]]))))
        writer.add_outline_item(title="Inicio", page_number=0)
        writer.add_outline_item(title="Final", page_number=1)
        out = BytesIO()
        writer.write(out)
        data = out.getvalue()
        book = Library()
        key = book.add("Libro.pdf", data)
        entry = book.books[key]
        self.assertEqual(entry.pop("chapter_index"), [["Inicio", 0], ["Final", 7]])
        entry["anchor"] = 8
        book.add("Libro.pdf", data)
        self.assertEqual((entry["anchor"], entry["chapter_index"][1]), (8, ["Final", 7]))
        self.assertEqual(extract_pdf(sample_pdf([["Texto."]]), with_toc=True)[2], [])
