"""Importación local y medición de lectura para el prototipo."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import re
from epub_reader import extract_epub

def extract_pdf(data, *, with_toc=False):
    if b"%PDF-" not in data[:1024]:
        raise ValueError("El archivo no es un PDF válido.")
    from pypdf import PdfReader
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("El PDF está protegido con contraseña.")
    if len(reader.pages) > 500:
        raise ValueError("Para esta prueba elige un PDF de hasta 500 páginas.")
    pages = [[line.strip() for line in (p.extract_text() or "").splitlines()] for p in reader.pages]
    pages = [[line for line in lines if line] for lines in pages]
    edge_counts = Counter(line for lines in pages if len(lines) > 2 for line in set((lines[0], lines[-1])))
    repeated = {line for line,n in edge_counts.items() if n > 1 and n >= .6*len(pages)}
    clean = []
    offsets = {}
    offset = 0
    for number, lines in enumerate(pages, 1):
        kept = []
        for i, line in enumerate(lines):
            if len(lines) > 2 and i in (0,len(lines)-1):
                if line in repeated or (i == len(lines)-1 and len(pages)>1 and line == str(number)):
                    continue
            kept.append(line)
        if kept:
            offsets[number - 1] = offset
            block = " ".join(kept)
            offset += sum(not c.isspace() for c in block)
            clean.append(block)
    if not clean:
        raise ValueError("No hay texto seleccionable. Esta versión no lee documentos escaneados.")
    result = "\n\n".join(clean), len(pages)
    if not with_toc:
        return result
    toc = []
    try:
        outline = reader.outline
    except Exception:
        outline = []
    stack = [iter(outline)]
    while stack and len(toc) < 2000:
        item = next(stack[-1], None)
        if item is None:
            stack.pop()
        elif isinstance(item, list):
            stack.append(iter(item))
        else:
            try:
                page = reader.get_destination_page_number(item)
                title = " ".join(str(item.title).split())
                if page in offsets and title:
                    toc.append([title, offsets[page]])
            except Exception:
                continue
    return (*result, toc)

def pdf_text(data):
    return extract_pdf(data)[0]

class Library:
    def __init__(self, directory=None):
        self.directory = Path(directory) if directory else None
        self.books = {}
        if self.directory:
            self.directory.mkdir(parents=True, exist_ok=True)
            try:
                self.books = json.loads((self.directory / "books.json").read_text())
            except (OSError, ValueError):
                pass

    def add(self, name, data):
        key = sha256(data).hexdigest()
        suffix = Path(name).suffix.lower()
        epub = suffix == ".epub" or (not suffix and data.startswith(b"PK"))
        if key not in self.books and epub:
            title, text, chapters, toc = extract_epub(data, with_toc=True)
            self.books[key] = {"title": title or Path(name).stem, "text": text,
                               "format": "epub", "epub_chapters": chapters, "chapter_index": toc,
                               "document_words": words(text)}
            self.save()
        elif key not in self.books:
            text, page_count, toc = extract_pdf(data, with_toc=True)
            self.books[key] = {"title": Path(name).stem, "text": text,
                               "format": "pdf", "pdf_pages": page_count, "chapter_index": toc, "document_words": words(text)}
            self.save()
        elif "chapter_index" not in self.books[key] or (not epub and "pdf_pages" not in self.books[key]):
            entry = self.books[key]
            if epub:
                _, _, _, toc = extract_epub(data, with_toc=True)
            else:
                _, page_count, toc = extract_pdf(data, with_toc=True)
                entry.update(pdf_pages=page_count, document_words=words(entry["text"]))
            entry["chapter_index"] = toc
            self.save()
        return key

    def mark_opened(self, key):
        if key in self.books:
            opened = max((x.get("opened_order", 0) for x in self.books.values()), default=0)
            self.books[key].pop("hidden_from_history", None)
            self.books[key]["opened_order"] = opened + 1
            self.save()

    def hide_from_history(self, key):
        if key in self.books and self.books[key].get("hidden_from_history") is not True:
            self.books[key]["hidden_from_history"] = True
            self.save()

    def ordered_items(self):
        return sorted(reversed(list(self.books.items())),
                      key=lambda item: item[1].get("opened_order", 0), reverse=True)

    def save(self):
        if self.directory:
            tmp = self.directory / "books.tmp"
            tmp.write_text(json.dumps(self.books, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.directory / "books.json")

class Reading:
    def __init__(self, record):
        self.record = record
        self.seen = set(record.get("seen", []))
        self.seconds = record.get("seconds", 0)
        self.words = record.get("words", 0)
        self.current = None

    def observe(self, row, words, now):
        previous = self.current
        self.current = (row, words, now) if row is not None else None
        if previous is None:
            return
        index, tokens, started = previous
        if row == index:
            self.current = previous
            return
        # An instant swipe is not evidence of reading. Cap single uninterrupted dwell.
        duration = now - started
        if index not in self.seen and .25 <= duration <= 15 and (row is None or row == index+1):
            self.seen.add(index)
            self.words += tokens
            self.seconds += duration

    def persist(self):
        self.record.update(seen=sorted(self.seen), words=self.words, seconds=self.seconds)

    def document_extent(self):
        if self.record.get("format") == "epub":
            return ("Secciones del EPUB", str(self.record.get("epub_chapters", "No disponible")))
        pages = self.record.get("pdf_pages")
        return ("Páginas del PDF", str(pages) if pages is not None else "No disponible")

    def stats(self):
        total_words = self.record.get("document_words")
        if total_words is None:
            total_words = words(self.record.get("text",""))
        seconds = round(self.seconds)
        rate = str(round(self.words * 60 / self.seconds)) if self.seconds and self.words else "Sin datos"
        duration = f"{seconds//3600} h {(seconds//60)%60:02d} min {seconds%60:02d} s" if seconds >= 3600 else f"{seconds//60} min {seconds%60:02d} s"
        return [
            self.document_extent(),
            ("Palabras del documento", str(total_words)),
            ("Palabras/minuto (est.)", rate),
            ("Tiempo activo", duration),
            ("Palabras medidas", str(self.words)),
        ]

    def summary(self):
        seconds = round(self.seconds)
        rate = f"{round(self.words*60/self.seconds)} ppm aprox." if self.seconds and self.words else "Sin datos de ritmo"
        return f"Tiempo activo: {seconds//60} min {seconds%60:02d} s · {rate}"

def words(line):
    return len(re.findall(r"\b[\w]+(?:[-’'][\w]+)*\b", line))
